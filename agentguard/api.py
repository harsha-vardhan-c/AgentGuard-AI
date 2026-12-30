from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi import Request as HTTPRequest
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from . import config
from .store import Store
from .workflow import submit, decide, execute, verify
from .auth import login, demo_login, check_demo_action, roles, credentials, login_limiter
from .mcp_client import discover

app = FastAPI(
    title="AgentGuard AI",
    version="2.0.0",
    description="Local simulated enterprise IT operations with governed MCP execution.",
)
static = Path(__file__).parent / "static"
app.mount("/assets", StaticFiles(directory=static), name="assets")


def store():
    return Store()


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=3, max_length=1500)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    approve: bool
    note: str = Field(min_length=1, max_length=300)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static / "index.html")


@app.get("/api/health")
async def health():
    store()
    try:
        tools = await discover()
        return {
            "mode": config.MODE,
            "mcp": "connected",
            "tools": len(tools),
            "model": config.GEMINI_MODEL
            if config.MODE == "gemini"
            else "Deterministic demo",
        }
    except Exception:
        return {"mode": config.MODE, "mcp": "unavailable", "tools": 0}


class Credentials(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=512)


@app.post("/api/login")
def signin(body: Credentials, request: HTTPRequest):
    login_limiter.check(request.client.host if request.client else "unknown")
    return login(body.name, body.password)


class DemoRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["employee", "manager", "auditor"]


@app.get("/api/demo-config", include_in_schema=False)
def demo_config():
    return {"enabled": config.PUBLIC_DEMO_ENABLED}


@app.post("/api/demo-login")
def demo_signin(body: DemoRole, request: HTTPRequest):
    if not config.PUBLIC_DEMO_ENABLED:
        raise HTTPException(404, "Public demo is disabled.")
    login_limiter.check(request.client.host if request.client else "unknown")
    return demo_login(body.role)


@app.get("/api/workspace")
def workspace(user=roles("employee", "manager", "auditor", "admin")):
    s = store()
    role = credentials[user]
    actor = user if role == "employee" else None
    req = s.rows("requests", actor)
    events = s.rows("audit")
    if actor:
        ids = {x["id"] for x in req}
        events = [e for e in events if e["request_id"] in ids]
    if role == "manager":
        req = [
            x
            for x in req
            if x["tool"] in ("grant_software_access", "revoke_software_access")
        ]
        events = []
    return dict(
        requests=req,
        events=events,
        tickets=s.rows("tickets", actor) if role in ("admin", "employee") else [],
        access=s.rows("access", actor) if role in ("admin", "employee") else [],
        verification=s.verify() if role == "auditor" else None,
    )


@app.post("/api/requests")
def request(body: Request, raw_request: HTTPRequest, user=roles("employee")):
    check_demo_action(raw_request)
    return submit(user, body.message)


@app.post("/api/review/{rid}")
def review_action(rid: str, body: Review, raw_request: HTTPRequest, user=roles("manager")):
    check_demo_action(raw_request)
    try:
        return decide(rid, body.approve, body.note)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/retry/{rid}")
def retry(rid: str, raw_request: HTTPRequest, user=roles("employee")):
    check_demo_action(raw_request)
    r = store().fetch(rid)
    if not r or r["actor"] != user or r["status"] not in ("ready", "approved"):
        raise HTTPException(409, "Unavailable")
    execute({"rid": rid})
    verify({"rid": rid})
    return store().fetch(rid)


@app.post("/api/resolve/{tid}")
def resolve(tid: str, user=roles("admin")):
    s = store()
    with s.tx() as c:
        if not c.execute(
            "UPDATE tickets SET status='resolved' WHERE id=? AND status!='resolved'",
            (tid,),
        ).rowcount:
            raise HTTPException(409, "Unavailable")
        s.events(c, tid, user, "ticket_resolved", {"id": tid})
    return {"status": "resolved"}


@app.get("/api/tools")
async def tools(user=roles("employee", "admin", "auditor")):
    return await discover()
