# AgentGuard AI

**A governed AI agent for IT service desk automation.**

AgentGuard turns employee requests into support tickets and software access requests. Gemini proposes actions, policy rules validate them, and a human manager approves sensitive changes before execution.

**[Live demo](https://agentguard-ai-vddc.onrender.com)** · [Evaluation results](docs/ROBUSTNESS_RESULTS.md)

## See it in action

Choose an Employee, Manager or Auditor demo role — no password required.

**Employee workspace** — one natural-language request creates a ticket and queues a VPN access change for approval.

![Employee workspace showing an executed ticket and pending VPN request](docs/screenshots/workspace.jpg)

**Manager approvals** — the manager reviews the exact resource, permission and reason before approving or rejecting the change.

![Manager approval queue](docs/screenshots/manager-review.jpg)

**Public demo login** — explore all three roles.

![Public demo login](docs/screenshots/login.jpg)

## Key features

- Natural-language planning with Gemini function calling and seven MCP tools.
- Multi-action requests, ticket creation and status lookup.
- Role-based policy validation, catalog allowlists and department restrictions.
- Human-in-the-loop approvals with LangGraph checkpoints.
- Separate MCP execution boundary, verified tool results and safe retries.
- Audit trail, token usage, planning latency and robustness evaluations.

## Architecture

```mermaid
flowchart TD
    A[Employee UI] --> B[FastAPI: authentication and request screening]
    B --> C[Gemini: propose tool calls]
    C --> D[LangGraph: policy validation]
    D -->|Allowed| E[MCP server]
    D -->|Approval required| F[Manager review]
    D -->|Denied or unclear| G[Record outcome]
    F -->|Approved| E
    F -->|Rejected or expired| G
    E --> H[(SQLite)]
    H --> I[Verified result and audit trail]
    G --> H
```

| Layer | Stack |
|---|---|
| AI planner | Gemini 3.5 Flash-Lite, function calling |
| Orchestration | LangGraph, human-in-the-loop |
| Backend | Python 3.12, FastAPI, Pydantic, JWT |
| Tools | MCP Python SDK 1.x, Streamable HTTP |
| Frontend | React, TypeScript, CSS |
| Storage | SQLite |
| Deployment | Docker, Render |
| Evaluation | unittest, JSON/CSV reports |

## Evaluation

| Documented test | Result |
|---|---:|
| Live Gemini robustness baseline | 55/60 (91.7%) |
| Model-routed subset of baseline | 43/48 (89.6%) |
| Targeted retest of five previously failing cases | 5/5 |
| Local regression suite | 46 tests |

The targeted retest includes four pre-planner clarifications and one Gemini-routed case. A fresh full live run is still needed to establish post-fix accuracy. The robustness runner checks planning and policy decisions without executing business tools. See [methodology and results](docs/ROBUSTNESS_RESULTS.md).

## Run locally

Requires Python 3.12. From the repository in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe configure.py
.\.venv\Scripts\python.exe run.py
```

Open http://127.0.0.1:8000 (API docs: http://127.0.0.1:8000/docs). The internal MCP server runs on port 8001.

The setup generates private demo credentials in `.env` and defaults to offline mode. For Gemini, run `configure.py --gemini` and enter your own API key securely. Never commit `.env`.

To run tests, with the application running where required:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m tests.robustness --live --delay 2
```

Live evaluations require a Gemini key and consume API quota.

## Scope and limitations

This is a production-oriented portfolio prototype, not a production IT deployment. All employees, tickets and access grants are simulated. The public demo is a shared fictional sandbox with no tenant isolation; Render's free instance can sleep and its database can reset. Never enter personal information or secrets. Heuristic screening can miss cases, rate limits are process-local, and the audit hash chain has no external anchor.

The agent proposes bounded independent tool calls rather than recursively replanning from tool results. The application, not the model, controls authorization.
