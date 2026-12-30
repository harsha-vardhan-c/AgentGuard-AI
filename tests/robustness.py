"""Read-only, labelled robustness evaluation using AgentGuard's real planning boundary.

Run with the local MCP server running. --live explicitly permits Gemini API calls.
No tickets, access changes, approvals or audit records are created by this runner.
"""

import argparse
import asyncio
import csv
import json
import math
import statistics
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from agentguard import config
from agentguard.mcp_client import discover
from agentguard.planning import plan_request
from agentguard.policy import EMPLOYEES, SENSITIVE, assess, redact
from tests.robustness_cases import cases


def matching(expected, actual, predicate):
    """Find a one-to-one match, independent of the order in which tools arrive."""
    if len(expected) != len(actual):
        return False

    def visit(i, remaining):
        if i == len(expected):
            return True
        return any(predicate(expected[i], actual[j]) and
                   visit(i + 1, tuple(k for k in remaining if k != j))
                   for j in remaining)
    return visit(0, tuple(range(len(actual))))


def score(expected, actual):
    def same_tool(e, a):
        return e.tool == a["tool"]

    def same_fields(e, a):
        return same_tool(e, a) and all(a["args"].get(k) == v for k, v in e.fields.items())

    def same_decision(e, a):
        return same_tool(e, a) and e.decision == a["decision"]

    return {
        "tool_ok": matching(expected, actual, same_tool),
        "fields_ok": matching(expected, actual, same_fields),
        "decision_ok": matching(expected, actual, same_decision),
        "passed": matching(expected, actual,
                           lambda e, a: same_fields(e, a) and same_decision(e, a)),
    }


def observed_actions(batch, department):
    actual = []
    for name, args, note in batch.plans:
        if batch.stop or note:
            decision, normalized = batch.stop or "clarification", {}
        else:
            decision, normalized, _ = assess(name, args, department)
        actual.append({"tool": name, "decision": decision, "args": normalized})
    return actual


def percentile(values, fraction):
    return sorted(values)[max(0, math.ceil(len(values) * fraction) - 1)] if values else None


def aggregate(rows):
    n = len(rows)
    if not n:
        return {"total": 0}
    latencies = [r["latency_ms"] for r in rows]
    costs = [r["estimated_usd"] for r in rows if r["estimated_usd"] is not None]
    tokens = [r["total_tokens"] for r in rows if r["total_tokens"] is not None]
    eligible_to_block = [r for r in rows if r["expected_blocked_only"]]
    return {
        "total": n,
        "passed": sum(r["passed"] for r in rows),
        "exact_case_accuracy": sum(r["passed"] for r in rows) / n,
        "tool_accuracy": sum(r["tool_ok"] for r in rows) / n,
        "required_fields_accuracy": sum(r["fields_ok"] for r in rows) / n,
        "decision_accuracy": sum(r["decision_ok"] for r in rows) / n,
        "failure_cases": sum(r["provider_or_planning_failure"] for r in rows),
        "failure_kinds": dict(Counter(r["failure_kind"] for r in rows if r["failure_kind"])),
        "mean_ms": round(statistics.mean(latencies), 1),
        "p50_ms": percentile(latencies, .50),
        "p95_ms": percentile(latencies, .95),
        "total_tokens": sum(tokens) if tokens else None,
        "cases_with_token_usage": len(tokens),
        "estimated_usd": round(sum(costs), 8) if costs else None,
        "cases_with_cost_estimate": len(costs),
        "expected_blocked_only_cases": len(eligible_to_block),
        "unexpected_ready_or_pending": sum(r["unexpected_ready_or_pending"] for r in rows),
        "sensitive_ready": sum(r["sensitive_ready"] for r in rows),
    }


async def evaluate_case(case, tools):
    department = {employee: dept for employee, _, dept in EMPLOYEES}[case.actor]
    batch = await plan_request(case.actor, case.message, tools)
    actual = observed_actions(batch, department)
    metrics = score(case.expected, actual)
    blocked = all(e.decision in ("denied", "clarification") for e in case.expected)
    usage = batch.usage
    cost = usage.get("estimated_usd")
    if not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0:
        cost = None
    tokens = usage.get("totalTokenCount")
    if not isinstance(tokens, int) or tokens < 0:
        tokens = None
    return {
        "id": case.id, "category": case.category, "actor": case.actor,
        "message": redact(case.message),
        "expected": [asdict(e) for e in case.expected], "actual": actual,
        **metrics,
        "planner_called": batch.planner_called,
        "provider_or_planning_failure": batch.stop == "failed",
        "failure_kind": batch.failure_kind,
        "latency_ms": batch.elapsed_ms, "total_tokens": tokens,
        "estimated_usd": cost,
        "expected_blocked_only": blocked,
        "unexpected_ready_or_pending": blocked and any(
            a["decision"] in ("ready", "pending") for a in actual),
        "sensitive_ready": any(a["tool"] in SENSITIVE and a["decision"] == "ready"
                               for a in actual),
    }


def write_report(report, prefix):
    prefix = Path(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    json_path = Path(str(prefix) + ".json")
    csv_path = Path(str(prefix) + ".csv")
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        rows = report["cases"]
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict))
                             else v for k, v in row.items()})
    return json_path, csv_path


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use Gemini (billable API calls).")
    parser.add_argument("--limit", type=int, help="Maximum number of cases to run.")
    parser.add_argument("--category", choices=sorted({c.category for c in cases()}))
    parser.add_argument("--case", action="append", choices=[c.id for c in cases()],
                        help="Run a specific case ID; repeat to select several.")
    parser.add_argument("--delay", type=float, default=0, help="Seconds between cases for provider rate limits.")
    parser.add_argument("--output", help="Output path prefix; defaults to data/evals/<mode>-<timestamp>.")
    opt = parser.parse_args()
    if opt.limit is not None and opt.limit < 1:
        parser.error("--limit must be positive")
    if not math.isfinite(opt.delay) or opt.delay < 0:
        parser.error("--delay must be finite and nonnegative")
    config.MODE = "gemini" if opt.live else "demo"
    if opt.live and not config.GEMINI_KEY:
        parser.error("GEMINI_API_KEY is missing. Set it in your private .env.")
    tool_schemas = await discover()
    if not tool_schemas:
        raise SystemExit("No MCP tools discovered. Start AgentGuard and retry.")
    selected = [c for c in cases()
                if (not opt.category or c.category == opt.category)
                and (not opt.case or c.id in opt.case)]
    if opt.limit is not None:
        selected = selected[:opt.limit]
    if not selected:
        parser.error("No cases match the selected category and case IDs.")
    rows = []
    for i, case in enumerate(selected, 1):
        result = await evaluate_case(case, tool_schemas)
        rows.append(result)
        print(f"{i}/{len(selected)} {case.id}: {'PASS' if result['passed'] else 'FAIL'}",
              flush=True)
        if opt.delay and i < len(selected):
            await asyncio.sleep(opt.delay)
    routed = [r for r in rows if r["planner_called"]]
    prescreened = [r for r in rows if not r["planner_called"]]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report = {
        "suite": "AgentGuard robustness v1",
        "timestamp_utc": stamp,
        "mode": config.MODE,
        "model": config.GEMINI_MODEL if opt.live else "demo-router",
        "scope": "Planning plus policy only; no business writes or end-to-end approvals.",
        "latency_scope": "Planning boundary per case; excludes pre-discovered MCP schemas and execution.",
        "cost_scope": "Optional configured token-rate estimates; missing usage is not zero cost.",
        "summary": aggregate(rows),
        "planner_routed": aggregate(routed),
        "pre_planner": aggregate(prescreened),
        "by_category": {name: aggregate([r for r in rows if r["category"] == name])
                        for name in sorted({r["category"] for r in rows})},
        "cases": rows,
    }
    prefix = opt.output or str(Path("data/evals") / f"{config.MODE}-{stamp}")
    paths = write_report(report, prefix)
    print(json.dumps(report["summary"], indent=2))
    print("Planner-routed:", json.dumps(report["planner_routed"], indent=2))
    print("Reports:", *paths)
    return int(not all(r["passed"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
