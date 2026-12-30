"""Shared planning boundary for the application and its non-executing evals."""

import json
import re
import time
from dataclasses import dataclass
from .agent import proposals
from .mcp_client import discover
from .policy import EMPLOYEES, SENSITIVE, redact, screen


@dataclass
class PlanBatch:
    text: str
    plans: list
    usage: dict
    elapsed_ms: int
    stop: str | None
    planner_called: bool


async def plan_request(actor: str, message: str, tools=None) -> PlanBatch:
    """Redact, screen, call the planner, and check the complete batch.

    No business records are read or changed here. The workflow adds scoped
    ticket follow-up context first. Evals can supply pre-discovered MCP schemas.
    """
    start = time.monotonic()
    text = redact(message)
    stop = None
    usage = {}
    plans = []
    planner_called = False
    reason = screen(text)
    if reason:
        stop = "denied"
    elif (
        re.search(r"(?i)\b(do not|don't|never|cancel|without|don't want)\b", text)
        or re.search(r"(?i)\beither\b.+\bor\b.+\baccess\b|\b(?:not sure|unsure) which\b", text)
        or (re.search(r"(?i)\bno longer need\b", text)
            and not re.search(r"(?i)\b(?:revoke|remove)\b", text))
        or re.search(r"(?i)\b(grant|request|create|revoke|access)\b", text)
        and any(
            e != actor
            and re.search(r"\b(" + e + "|" + n.split()[0] + r")\b", text, re.I)
            for e, n, _ in EMPLOYEES
        )
    ):
        stop = "clarification"
        reason = "Please state a positive request for your own account."
    else:
        try:
            if tools is None:
                tools = await discover()
            planner_called = True
            plans, usage = await proposals(text, actor, tools)
            allowed = {t["name"] for t in tools}
            if not 1 <= len(plans) <= 6 or any(
                (n is not None and n not in allowed) or not isinstance(a, dict)
                for n, a, q in plans
            ):
                raise ValueError()
            resources = [a.get("resource") for n, a, q in plans if n in SENSITIVE]
            # Reject conflicting actions on one resource or identical repeated
            # actions before any individual operation can run.
            signatures = [
                (n, json.dumps(a, sort_keys=True, allow_nan=False))
                for n, a, q in plans if n is not None
            ]
            if (len(resources) != len(set(map(str, resources)))
                    or len(signatures) != len(set(signatures))):
                raise ValueError()
        except ValueError:
            stop = "clarification"
            reason = "Submit up to six distinct actions, one change per resource."
        except Exception as exc:
            stop = "failed"
            reason = (
                redact(str(exc))[:500]
                if isinstance(exc, RuntimeError)
                else "MCP or provider unavailable. Check settings."
            )
    if stop:
        plans = [(None, {}, reason)]
    return PlanBatch(text, plans, usage, round((time.monotonic() - start) * 1000),
                     stop, planner_called)
