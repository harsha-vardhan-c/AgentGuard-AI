"""Shared planning boundary for the application and its non-executing evals."""

import json
import re
import time
from dataclasses import dataclass
import httpx
from .agent import GeminiHTTPError, proposals
from .mcp_client import discover
from .policy import CATALOG, EMPLOYEES, SENSITIVE, redact, screen


@dataclass
class PlanBatch:
    text: str
    plans: list
    usage: dict
    elapsed_ms: int
    stop: str | None
    planner_called: bool
    failure_kind: str | None = None


# Intent checks are conservative heuristics. The policy engine remains
# authoritative for tool schemas, catalog permissions, and identity.
RESOURCE_PATTERNS = {
    "github-engineering": r"\b(?:git[ -]?hub|engineering repo(?:sitory)?|repository|repo)\b",
    "vpn": r"\b(?:vpn|virtual private network)\b",
    "figma": r"\b(?:figma|design workspace)\b",
    "power-bi": r"\b(?:power[ -]?bi|reporting workspace)\b",
}


def _one_edit(word, target):
    """Recognize a small typo in a distinctive product name."""
    if len(word) == len(target):
        return sum(a != b for a, b in zip(word, target)) <= 1
    if abs(len(word) - len(target)) != 1:
        return False
    longer, shorter = (word, target) if len(word) > len(target) else (target, word)
    return any(longer[:i] + longer[i + 1:] == shorter for i in range(len(longer)))


def mentioned_resources(text):
    lower = text.lower()
    resources = {name for name, pattern in RESOURCE_PATTERNS.items() if re.search(pattern, lower)}
    words = re.findall(r"[a-z]+", lower)
    for resource, brand in (("github-engineering", "github"), ("figma", "figma"), ("power-bi", "powerbi")):
        if any(_one_edit(word, brand) for word in words):
            resources.add(resource)
    return resources


def ticket_references(text):
    found = re.findall(r"(?i)\bIT-[A-Z0-9-]*", text)
    valid = {value.upper() for value in found if re.fullmatch(r"(?i)IT-[A-F0-9]{8}", value)}
    return found, valid


def access_change_requested(text):
    return bool(re.search(
        r"(?i)\b(?:need|want|request|grant|revoke|remove|enable|obtain|give|provide|require|get)\b[^.!?;\n]{0,90}\baccess\b|\baccess\b[^.!?;\n]{0,30}\b(?:chahiye|chaiye)\b",
        text,
    ))


def catalog_browse_requested(text):
    return bool(re.search(
        r"(?i)\b(?:catalog|catlog|available (?:software|apps|applications)|(?:which|what) (?:software|apps|applications))\b",
        text,
    ))


def clarification_needed(text):
    """Catch specific under-specified requests without substituting read tools."""
    found, valid = ticket_references(text)
    lookup = re.search(r"(?i)\b(?:status|check|track|inspect|look up|retrieve|view|show|find)\b", text)
    if lookup and any(value.upper() not in valid for value in found):
        return "Please provide a valid ticket ID (IT- followed by eight hexadecimal characters)."
    if (lookup and re.search(r"(?i)\b(?:ticket|incident)\b", text)
            and not re.search(r"(?i)\b(?:tickets|incidents|list|all|create|raise|open a ticket)\b", text)
            and not valid):
        return "Which ticket should I check? Please provide its ticket ID."

    incident = re.search(r"(?i)\b(?:ticket|issue|problem|broken|error|trouble|not working|failed)\b", text)
    if (access_change_requested(text) and not mentioned_resources(text)
            and not catalog_browse_requested(text) and not incident):
        return "Which supported resource do you need? Choose GitHub, VPN, Figma or Power BI."
    return None


def check_references(text, plans):
    """Do not allow the planner to invent a specific target for an action."""
    _, valid_tickets = ticket_references(text)
    resources = mentioned_resources(text)
    employees = {value.upper() for value in re.findall(r"(?i)\bE[0-9]{3}\b", text)}
    for name, args, _ in plans:
        if name == "list_catalog" and access_change_requested(text) and not catalog_browse_requested(text):
            return "Please clarify the access change you need."
        elif (name == "search_tickets" and valid_tickets
              and not re.search(r"(?i)\b(?:tickets|incidents|list|all)\b", text)):
            return "Please confirm which specific ticket you want to check."
        elif name == "get_ticket_status":
            ticket = args.get("ticket_id")
            if not isinstance(ticket, str) or ticket.upper() not in valid_tickets:
                return "Please provide the exact ticket ID to check."
            args["ticket_id"] = ticket.upper()
        elif name == "get_employee":
            employee = args.get("employee_id")
            if not isinstance(employee, str) or employee.upper() not in employees:
                return "Please provide the employee ID to look up."
            args["employee_id"] = employee.upper()
        elif name in SENSITIVE:
            resource = args.get("resource")
            if isinstance(resource, str) and resource in CATALOG and resource not in resources:
                return "Please specify the exact catalog resource for this access change."
    return None


def targets_other_employee(text, actor):
    """Preserve identity checks without treating ordinary 'dev' as a person."""
    if not re.search(r"(?i)\b(?:grant|request|create|revoke|access|give|provide|remove|raise|open)\b", text):
        return False
    for employee, name, _ in EMPLOYEES:
        if employee == actor:
            continue
        first = name.split()[0]
        if re.search(r"\b(?:" + re.escape(employee) + "|" + re.escape(name) + r")\b", text, re.I):
            return True
        if first.casefold() != "dev":
            if re.search(r"\b" + re.escape(first) + r"\b", text, re.I):
                return True
            continue
        # "Dev" is both an employee's first name and a common technical term.
        # Treat it as a person in explicit recipient/ownership contexts, not
        # when it modifies technical work, environments or teams.
        technical = r"(?!\s+(?:work|team|environment|env|server|project|testing|tasks?|tools?|machine|build|branch|ops|access|setup|system|instance|app|container|cluster|database|db|pipeline|purposes?|deployment)\b)"
        if re.search(
            r"(?i)\b(?:for|to|on behalf of|give|grant|provide|request|revoke|remove)\s+dev\b"
            + technical + r"|\bdev(?:['’]s\b|\s+(?:needs?|wants?|requires?|requested)\b)"
            r"|\b(?:give|grant|provide)\s+dev\s+access\b",
            text,
        ):
            return True
    return False


def classify_failure(exc, planner_called):
    if not planner_called:
        return "mcp_discovery_error"
    if isinstance(exc, GeminiHTTPError):
        return f"gemini_http_{exc.status_code}"
    if isinstance(exc, httpx.TimeoutException):
        return "provider_timeout"
    if isinstance(exc, httpx.TransportError):
        return "provider_transport_error"
    return "planner_error"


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
    failure_kind = None
    reason = screen(text)
    if reason:
        stop = "denied"
    elif (
        re.search(r"(?i)\b(do not|don't|cancel|without|don't want)\b", text)
        # "Never starts" or "never received access" describes a problem.
        # Negative action instructions still require clarification.
        or re.search(
            r"(?i)\bnever[\s,]+(?:(?:ever|again|please|automatically|under any circumstances|for any reason|at any time)[\s,]+)*"
            r"(?:grant|give|request|revoke|remove|enable|obtain|provide|create|raise|open|report|submit|execute|approve|allow|want|need|ask)\b", text
        )
        or re.search(r"(?i)\beither\b.+\bor\b.+\baccess\b|\b(?:not sure|unsure) which\b", text)
        or (re.search(r"(?i)\bno longer need\b", text)
            and not re.search(r"(?i)\b(?:revoke|remove)\b", text))
        or targets_other_employee(text, actor)
    ):
        stop = "clarification"
        reason = "Please state a positive request for your own account."
    elif reason := clarification_needed(text):
        stop = "clarification"
    else:
        try:
            if tools is None:
                tools = await discover()
            planner_called = True
            plans, usage = await proposals(text, actor, tools)
        except Exception as exc:
            stop = "failed"
            failure_kind = classify_failure(exc, planner_called)
            reason = (
                redact(str(exc))[:500]
                if isinstance(exc, RuntimeError)
                else "MCP or provider unavailable. Check settings."
            )
        else:
            try:
                allowed = {t["name"] for t in tools}
                if not 1 <= len(plans) <= 6 or any(
                    (n is not None and n not in allowed) or not isinstance(a, dict)
                    for n, a, q in plans
                ):
                    raise ValueError()
                if reason := check_references(text, plans):
                    stop = "clarification"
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
            except (ValueError, TypeError):
                stop = "clarification"
                reason = "Submit up to six distinct actions, one change per resource."
    if stop:
        plans = [(None, {}, reason)]
    return PlanBatch(text, plans, usage, round((time.monotonic() - start) * 1000),
                     stop, planner_called, failure_kind)
