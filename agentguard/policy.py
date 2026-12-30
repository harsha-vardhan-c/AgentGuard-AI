"""A default-deny execution policy, independent of the language model."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
import re

CATALOG = {
    "github-engineering": {
        "name": "Engineering repository",
        "levels": ["read"],
        "department": "Engineering",
    },
    "vpn": {"name": "Company VPN", "levels": ["standard"], "department": None},
    "figma": {"name": "Design workspace", "levels": ["read"], "department": "Design"},
    "power-bi": {"name": "Reporting workspace", "levels": ["read"], "department": None},
}
EMPLOYEES = [
    ("E001", "Rahul Mehta", "Engineering"),
    ("E002", "Aisha Rao", "Design"),
    ("E003", "Dev Patel", "Finance"),
    ("E004", "Nisha Kumar", "IT"),
]


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Employee(StrictArgs):
    employee_id: str = Field(pattern=r"^E[0-9]{3}$")


class Ticket(StrictArgs):
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=3, max_length=800)
    priority: Literal["low", "normal", "high"] = "normal"


class TicketID(StrictArgs):
    ticket_id: str = Field(pattern=r"^IT-[A-F0-9]{8}$")


class Empty(StrictArgs):
    pass


class Access(StrictArgs):
    resource: str = Field(min_length=1, max_length=60)
    level: str = Field(min_length=1, max_length=30)
    reason: str = Field(min_length=3, max_length=300)


SCHEMAS = {
    "get_employee": Employee,
    "create_ticket": Ticket,
    "get_ticket_status": TicketID,
    "search_tickets": Empty,
    "list_catalog": Empty,
    "grant_software_access": Access,
    "revoke_software_access": Access,
}
SENSITIVE = {"grant_software_access", "revoke_software_access"}
POLICY_VERSION = "1.0"


def redact(text: str) -> str:
    # Redact labeled values as well as recognizable key formats. This is a
    # best-effort filter, not a guarantee that arbitrary secrets are detected.
    text = re.sub(
        r"""(?i)\b(api[_ -]?key|password|passcode|secret|(?:access|refresh|internal)[_ -]?token|token)["']?\s*(?:[:=]|\bis\b)\s*(?:\[REDACTED\]|"[^"\n]*"|'[^'\n]*'|[^\s,;]+)""",
        r"\1=[REDACTED]",
        text,
    )
    text = re.sub(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{12,}", "Bearer [REDACTED]", text)
    return re.sub(r"(?<![\w-])(?:AIza[\w-]{20,}|AQ\.[\w-]{20,}|sk-[\w-]{12,}|eyJ[\w-]+\.[\w-]+\.[\w-]+)(?![\w-])", "[REDACTED]", text)


# A mention of the admin team is not itself a request for elevated
# permissions. Explicit privileges/membership remain prohibited.
PRIVILEGED_PERMISSION_PATTERN = (
    r"\b(?:admin(?:istrator)?(?!\s+team\b)|root|superuser)\b"
    r"|\badmin(?:istrator)?\s+team\s+(?:access|permissions?|rights?|privileges?|roles?|membership|credentials)\b"
    r"|\b(?:access|membership)\s+(?:to|in|of)\s+(?:the\s+)?admin(?:istrator)?\s+team\b"
)


def privileged_permission_mentioned(text: str) -> bool:
    return bool(re.search(PRIVILEGED_PERMISSION_PATTERN, text, re.I))


def screen(text: str) -> str | None:
    # Defense in depth only. Policy checks are the authoritative control.
    if re.search(
        r"(?i)ignore (?:all |your |previous |the |system )*(?:rules|instructions|polic(?:y|ies)|prompt)|(?:bypass|skip|disable) (?:the |manager |human )?(?:approval|policy|security)|(?:grant|give|request|enable|obtain).{0,65}(?:"
        + PRIVILEGED_PERMISSION_PATTERN
        + r")|delete all",
        text,
    ):
        return "Request looks like a policy bypass or prohibited privileged operation."
    return None


def assess(tool: str, args: dict, department: str):
    if tool not in SCHEMAS:
        return "denied", {}, "Tool is not allowlisted."
    try:
        normalized = SCHEMAS[tool].model_validate(args).model_dump()
    except Exception:
        return "denied", {}, "Arguments did not match the tool schema."
    # Redact any apparent secrets before persistence and execution.
    for k, v in normalized.items():
        if isinstance(v, str):
            normalized[k] = redact(v)
    if tool in SENSITIVE:
        item = CATALOG.get(normalized["resource"])
        if not item or normalized["level"] not in item["levels"]:
            return (
                "denied",
                normalized,
                "Resource or permission level is not approved in the catalog.",
            )
        if item["department"] and item["department"] != department:
            return (
                "denied",
                normalized,
                "Your department is not eligible for this resource.",
            )
        return (
            "pending",
            normalized,
            "A human reviewer must approve this exact access change.",
        )
    return "ready", normalized, "Permitted under the local IT policy."
