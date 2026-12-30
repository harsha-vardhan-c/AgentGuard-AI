import asyncio, sqlite3, re, time, threading
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.sqlite import SqliteSaver
from . import config
from .store import Store, new_id
from .policy import redact, SENSITIVE
from .agent import execute_record
from .planning import plan_request


class State(TypedDict, total=False):
    rid: str
    actor: str
    message: str
    tool: str | None
    args: dict
    model: str
    usage: dict
    ms: int
    stop: str | None
    note: str | None
    status: str


def policy(state):
    s = Store()
    r = s.fetch(state["rid"])
    if r["status"] == "planning":
        r = s.plan(
            state["rid"],
            state["tool"],
            state["args"],
            state["model"],
            state["usage"],
            state["ms"],
            stop=state["stop"],
            note=state["note"],
        )
    return {"status": r["status"]}


def review(state):
    answer = interrupt({"request": state["rid"]})
    s = Store()
    r = s.fetch(state["rid"])
    if r["status"] == "pending":
        r = s.review(state["rid"], answer["approve"], answer["note"])
    return {"status": r["status"]}


def execute(state):
    s = Store()
    r = s.fetch(state["rid"])
    for attempt in range(2):
        if r["status"] not in ("approved", "ready"):
            break
        start = time.monotonic()
        r = asyncio.run(execute_record(s, r))
        with s.tx() as c:
            s.events(
                c,
                r["id"],
                "workflow",
                "execution_attempt",
                {
                    "attempt": attempt + 1,
                    "ms": round((time.monotonic() - start) * 1000),
                    "status": r["status"],
                },
            )
        if "transport_warning" in r:
            time.sleep(0.25)
    return {"status": r["status"]}


def verify(state):
    s = Store()
    r = s.fetch(state["rid"])
    ok = r["status"] == "executed" and r["result"] is not None
    if ok and r["tool"] == "create_ticket":
        ok = any(t["id"] == r["result"]["id"] for t in s.rows("tickets", r["actor"]))
    if ok and r["tool"] in SENSITIVE:
        exists = any(
            a["resource"] == r["args"]["resource"] and a["level"] == r["args"]["level"]
            for a in s.rows("access", r["actor"])
        )
        ok = exists == (r["tool"] == "grant_software_access")
    with s.tx() as c:
        s.events(
            c, r["id"], "workflow", "read_back", {"verified": ok, "status": r["status"]}
        )
    return {"status": r["status"]}


def route(x):
    return {"pending": "review", "ready": "execute", "approved": "execute"}.get(
        x["status"], END
    )


def build():
    Store()
    g = StateGraph(State)
    for f in [policy, review, execute, verify]:
        g.add_node(f.__name__, f)
    g.add_edge(START, "policy")
    g.add_conditional_edges("policy", route)
    g.add_conditional_edges("review", route)
    g.add_edge("execute", "verify")
    g.add_edge("verify", END)
    return g.compile(
        checkpointer=SqliteSaver(
            sqlite3.connect(str(config.DB) + ".graph", check_same_thread=False)
        )
    )


graph = build()
lock = threading.Lock()


def thread(rid):
    return {"configurable": {"thread_id": rid}}


def decide(rid, approve, note):
    with lock:
        s = Store()
        r = s.fetch(rid)
        if not r or r["status"] != "pending":
            raise ValueError("Already decided or unavailable.")
        graph.invoke(
            Command(resume={"approve": approve, "note": redact(note)}), thread(rid)
        )
        return s.fetch(rid)


def submit(actor, message):
    s = Store()
    text = redact(message)
    previous = next(
        (
            r
            for r in s.rows("requests", actor)
            if r["status"] == "executed"
            and r["tool"] in ("get_ticket_status", "create_ticket")
        ),
        None,
    )
    if (
        re.search(
            r"(?i)\b(its status|status of (it|that|my last ticket)|last ticket|that ticket)\b",
            text,
        )
        and "IT-" not in text.upper()
    ):
        if previous:
            text += " " + previous["result"]["id"]
    model = "demo-router" if config.MODE == "demo" else config.GEMINI_MODEL
    batch = asyncio.run(plan_request(actor, text))
    text, plans, usage, elapsed, stop = (
        batch.text, batch.plans, batch.usage, batch.elapsed_ms, batch.stop
    )
    group = new_id("RUN-")
    rows = []
    for i, (tool, args, note) in enumerate(plans):
        rid = s.start(actor, text)
        with s.tx() as c:
            s.events(
                c,
                rid,
                actor,
                "batch",
                {"run": group, "index": i + 1, "size": len(plans)},
            )
        graph.invoke(
            dict(
                rid=rid,
                actor=actor,
                message=text,
                tool=tool,
                args=args,
                model=model,
                usage=usage if i == 0 else {},
                ms=elapsed if i == 0 else 0,
                stop=stop or ("clarification" if note else None),
                note=note,
            ),
            thread(rid),
        )
        rows.append(s.fetch(rid))
    return rows
