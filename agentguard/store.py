"""SQLite is the source of truth. Business writes, status and audit events commit together."""

import sqlite3, json, hashlib, uuid, time
from contextlib import contextmanager
from datetime import datetime, timezone
from . import config
from .policy import EMPLOYEES, CATALOG, assess, redact, POLICY_VERSION


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def new_id(prefix):
    return prefix + uuid.uuid4().hex


def unpack(row):
    if row is None:
        return None
    d = dict(row)
    for k in ("args", "result", "details", "usage"):
        if k in d and d[k] is not None:
            d[k] = json.loads(d[k])
    return d


class Store:
    def __init__(self, path=None):
        self.path = path or config.DB
        from pathlib import Path

        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS employees(id TEXT PRIMARY KEY,name TEXT NOT NULL,department TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tickets(id TEXT PRIMARY KEY,owner TEXT NOT NULL,title TEXT NOT NULL,description TEXT NOT NULL,priority TEXT NOT NULL,status TEXT NOT NULL,created TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS access(employee TEXT NOT NULL,resource TEXT NOT NULL,level TEXT NOT NULL,created TEXT NOT NULL,PRIMARY KEY(employee,resource,level));
            CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY,actor TEXT NOT NULL,message TEXT NOT NULL,tool TEXT,args TEXT,status TEXT NOT NULL,reason TEXT,reviewer TEXT,review_note TEXT,expires REAL,created TEXT NOT NULL,updated TEXT NOT NULL,result TEXT,model TEXT,usage TEXT,duration_ms INTEGER,policy_version TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,ts TEXT NOT NULL,request_id TEXT NOT NULL,actor TEXT NOT NULL,event TEXT NOT NULL,details TEXT NOT NULL,prev_hash TEXT NOT NULL,hash TEXT NOT NULL);
            """)
            c.executemany("INSERT OR IGNORE INTO employees VALUES(?,?,?)", EMPLOYEES)

    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA busy_timeout=10000")
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def events(self, c, rid, actor, event, details):
        last = c.execute(
            "SELECT seq,hash FROM audit ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        body = {
            "seq": (last["seq"] + 1 if last else 1),
            "ts": utc(),
            "request_id": rid,
            "actor": actor,
            "event": event,
            "details": details,
            "prev_hash": last["hash"] if last else "0" * 64,
        }
        c.execute(
            "INSERT INTO audit VALUES(?,?,?,?,?,?,?,?)",
            (
                body["seq"],
                body["ts"],
                rid,
                actor,
                event,
                canonical(details),
                body["prev_hash"],
                digest(body),
            ),
        )

    def employee(self, c, actor):
        e = c.execute("SELECT * FROM employees WHERE id=?", (actor,)).fetchone()
        if not e:
            raise ValueError("Unknown demo employee.")
        return dict(e)

    def start(self, actor, message):
        rid = new_id("REQ-")
        with self.tx() as c:
            self.employee(c, actor)
            c.execute(
                "INSERT INTO requests(id,actor,message,status,created,updated,policy_version) VALUES(?,?,?,'planning',?,?,?)",
                (rid, actor, redact(message), utc(), utc(), POLICY_VERSION),
            )
            self.events(c, rid, actor, "request_received", {"message": redact(message)})
        return rid

    def fetch(self, rid):
        with self.tx() as c:
            return unpack(
                c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
            )

    def plan(self, rid, tool, args, model, usage, ms, *, stop=None, note=None):
        with self.tx() as c:
            r = unpack(
                c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
            )
            if not r or r["status"] != "planning":
                raise ValueError("Request is not planning.")
            if stop:
                status, normalized, reason = stop, {}, redact(note or "Stopped.")
            else:
                status, normalized, reason = assess(
                    tool, args, self.employee(c, r["actor"])["department"]
                )
            c.execute(
                "UPDATE requests SET tool=?,args=?,status=?,reason=?,model=?,usage=?,duration_ms=?,expires=?,updated=? WHERE id=?",
                (
                    tool,
                    canonical(normalized),
                    status,
                    reason,
                    model,
                    canonical(usage or {}),
                    ms,
                    time.time() + 900 if status == "pending" else None,
                    utc(),
                    rid,
                ),
            )
            self.events(
                c,
                rid,
                "agent",
                "plan",
                {
                    "tool": tool,
                    "args": normalized,
                    "model": model,
                    "usage": usage or {},
                    "latency_ms": ms,
                },
            )
            self.events(
                c,
                rid,
                "policy",
                "policy_decision",
                {"decision": status, "reason": reason, "version": POLICY_VERSION},
            )
        return self.fetch(rid)

    def review(self, rid, approve, note):
        with self.tx() as c:
            r = unpack(
                c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
            )
            if not r or r["status"] != "pending":
                raise ValueError("Only a pending request can be reviewed.")
            if r["expires"] < time.time():
                status = "expired"
            else:
                status = "approved" if approve else "rejected"
            c.execute(
                "UPDATE requests SET status=?,reviewer=?,review_note=?,updated=? WHERE id=?",
                (status, "manager", redact(note), utc(), rid),
            )
            self.events(
                c,
                rid,
                "manager",
                "review",
                {
                    "decision": status,
                    "note": redact(note),
                    "action_digest": digest(
                        {"actor": r["actor"], "tool": r["tool"], "args": r["args"]}
                    ),
                },
            )
        return self.fetch(rid)

    def execute(self, rid, tool, args):
        """Only stored exact plans are executable; approval cannot be supplied by the model."""
        with self.tx() as c:
            r = unpack(
                c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
            )
            if not r:
                return {"status": "denied", "message": "Unknown request."}
            decision, normalized, why = assess(
                tool, args, self.employee(c, r["actor"])["department"]
            )
            exact = (
                r["tool"] == tool and r["args"] == normalized and decision != "denied"
            )
            if r["status"] == "executed" and exact:
                return {"status": "executed", "result": r["result"], "replayed": True}
            review_binding = False
            if r["status"] == "approved":
                review_event = c.execute(
                    "SELECT details FROM audit WHERE request_id=? AND event='review' ORDER BY seq DESC LIMIT 1",
                    (rid,),
                ).fetchone()
                if review_event:
                    evidence = json.loads(review_event["details"])
                    review_binding = evidence.get(
                        "decision"
                    ) == "approved" and evidence.get("action_digest") == digest(
                        {"actor": r["actor"], "tool": tool, "args": normalized}
                    )
            allowed = (
                exact
                and r["policy_version"] == POLICY_VERSION
                and (
                    (decision == "ready" and r["status"] == "ready")
                    or (
                        decision == "pending"
                        and r["status"] == "approved"
                        and r["reviewer"] == "manager"
                        and review_binding
                        and r["expires"] >= time.time()
                    )
                )
            )
            if not allowed:
                if (
                    exact
                    and r["status"] == "approved"
                    and r["expires"]
                    and r["expires"] < time.time()
                ):
                    c.execute(
                        "UPDATE requests SET status='expired',updated=? WHERE id=?",
                        (utc(), rid),
                    )
                self.events(
                    c,
                    rid,
                    "mcp",
                    "execution_blocked",
                    {
                        "tool": tool,
                        "reason": "Missing, expired or mismatched authorization.",
                    },
                )
                return {
                    "status": "denied",
                    "message": "Missing, expired or mismatched authorization.",
                }
            c.execute("SAVEPOINT operation")
            try:
                result = self.operation(c, r["actor"], tool, normalized)
            except Exception as e:
                c.execute("ROLLBACK TO operation")
                c.execute("RELEASE operation")
                message = (
                    str(e) if isinstance(e, ValueError) else "Tool execution failed."
                )
                c.execute(
                    "UPDATE requests SET status='failed',reason=?,updated=? WHERE id=?",
                    (message, utc(), rid),
                )
                self.events(
                    c, rid, "mcp", "tool_failed", {"tool": tool, "message": message}
                )
                return {"status": "failed", "message": message}
            c.execute("RELEASE operation")
            c.execute(
                "UPDATE requests SET status='executed',result=?,updated=? WHERE id=?",
                (canonical(result), utc(), rid),
            )
            self.events(
                c, rid, "mcp", "tool_executed", {"tool": tool, "result": result}
            )
            return {"status": "executed", "result": result}

    def operation(self, c, actor, tool, a):
        if tool == "get_employee":
            return self.employee(c, a["employee_id"])
        if tool == "list_catalog":
            return [{"resource": k, **v} for k, v in CATALOG.items()]
        if tool == "create_ticket":
            tid = "IT-" + uuid.uuid4().hex[:8].upper()
            c.execute(
                "INSERT INTO tickets VALUES(?,?,?,?,?,?,?)",
                (
                    tid,
                    actor,
                    a["title"],
                    a["description"],
                    a["priority"],
                    "escalated" if a["priority"] == "high" else "open",
                    utc(),
                ),
            )
            return dict(
                c.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
            )
        if tool == "get_ticket_status":
            row = c.execute(
                "SELECT * FROM tickets WHERE id=? AND owner=?", (a["ticket_id"], actor)
            ).fetchone()
            if not row:
                raise ValueError("Ticket not found in your own records.")
            return dict(row)
        if tool == "search_tickets":
            return [
                dict(x)
                for x in c.execute(
                    "SELECT * FROM tickets WHERE owner=? ORDER BY created DESC LIMIT 100",
                    (actor,),
                )
            ]
        if tool == "grant_software_access":
            c.execute(
                "INSERT OR IGNORE INTO access VALUES(?,?,?,?)",
                (actor, a["resource"], a["level"], utc()),
            )
            return {
                "employee": actor,
                "resource": a["resource"],
                "level": a["level"],
                "access": "granted",
                "simulated": True,
            }
        if tool == "revoke_software_access":
            count = c.execute(
                "DELETE FROM access WHERE employee=? AND resource=? AND level=?",
                (actor, a["resource"], a["level"]),
            ).rowcount
            return {
                "employee": actor,
                "resource": a["resource"],
                "level": a["level"],
                "access": "revoked" if count else "not present",
                "simulated": True,
            }
        raise ValueError("Unknown tool.")

    def rows(self, table, actor=None):
        if table not in {"employees", "tickets", "access", "requests", "audit"}:
            raise ValueError("Invalid table")
        where, params = "", ()
        if actor and table in {"tickets", "access", "requests"}:
            col = {"tickets": "owner", "access": "employee", "requests": "actor"}[table]
            where = f" WHERE {col}=?"
            params = (actor,)
        ordering = (
            " ORDER BY seq DESC"
            if table == "audit"
            else (
                " ORDER BY created DESC,rowid DESC"
                if table in {"tickets", "access", "requests"}
                else " ORDER BY id"
            )
        )
        with self.tx() as c:
            return [
                unpack(x)
                for x in c.execute(f"SELECT * FROM {table}" + where + ordering, params)
            ]

    def verify(self):
        prev = "0" * 64
        count = 0
        with self.tx() as c:
            for row in c.execute("SELECT * FROM audit ORDER BY seq"):
                try:
                    d = unpack(row)
                    claimed = d.pop("hash")
                    if (
                        d["seq"] != count + 1
                        or d["prev_hash"] != prev
                        or digest(d) != claimed
                    ):
                        return {
                            "ok": False,
                            "records": count,
                            "message": f"Audit mismatch at event {d['seq']}.",
                        }
                except Exception:
                    return {
                        "ok": False,
                        "records": count,
                        "message": "Malformed audit record.",
                    }
                prev = claimed
                count += 1
        return {
            "ok": True,
            "records": count,
            "head": prev,
            "message": "Chain internally consistent. Not proof against complete rewriting or suffix deletion.",
        }
