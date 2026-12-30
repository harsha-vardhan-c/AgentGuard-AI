# AgentGuard AI — Governed IT service desk agent

AgentGuard turns natural-language employee requests into IT support tickets and software access requests. A Gemini function-calling planner proposes actions; application policy and a human reviewer control what can actually execute.

This portfolio project uses **fictional employees and simulated IT tools**. It does not modify a real company's infrastructure.

## Live demo

**[Open AgentGuard AI](https://agentguard-ai-vddc.onrender.com)** — hosted on Render.

Choose **Employee**, **Manager**, or **Auditor** on the login page; no password is required. Request VPN access as an employee, then review it as a manager and inspect the audit trail as an auditor. The hosted demo uses Gemini function calling and simulated IT tools. The free instance may take time to wake up; the shared fictional database may reset on restart. Never enter personal data or secrets.

![Employee workspace](docs/Workspace.png)

## What it demonstrates

- **AI tool calling:** Gemini selects one to six independent actions from seven MCP tools.
- **Governance:** typed arguments, a catalog allowlist, department restrictions and default-deny validation.
- **Human approvals:** LangGraph interrupts sensitive changes until the manager reviews the exact stored action.
- **Execution:** a separate MCP server checks authorization, executes simulated operations and supports safe retries.
- **Accountability:** SQLite request history, execution traces, token and latency metadata, and an internally verifiable hash chain.
- **Evaluations:** deterministic regression tests and a 60-case robustness set that can run against the real Gemini planner.

## Architecture

```mermaid
flowchart TD
    A[Employee web UI] --> B[FastAPI authentication]
    B --> C[Redact and screen request]
    C --> D[Gemini or offline planner]
    D --> E[LangGraph and policy validation]
    E -->|Sensitive change| F[Manager review]
    E -->|Allowed| G[MCP execution]
    E -->|Denied or unclear| H[Record outcome]
    F -->|Approved| G
    F -->|Rejected or expired| H
    G --> I[(SQLite)]
    I --> J[Read-back and audit trace]
    H --> I
```

| Layer | Technology |
|---|---|
| Interface | React, TypeScript, bundled static assets |
| API and authentication | FastAPI, Pydantic, JWT |
| Planner | Gemini REST function calling or deterministic offline router |
| Workflow and approvals | LangGraph with SQLite checkpoints |
| Tool connection | MCP Python SDK 1.x, Streamable HTTP |
| Storage | SQLite, transactional business writes and audit events |
| Evaluation | Python, unittest, JSON and CSV evaluation reports |

## Windows quick start

Requires Python 3.12. Open PowerShell in the repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe configure.py
.\.venv\Scripts\python.exe run.py
```

Open http://127.0.0.1:8000. API documentation is at /docs. The internal MCP server uses port 8001. Stop both services with Ctrl+C. Node is unnecessary for normal use.

The setup creates a private .env with random demo passwords and an internal token. Open it locally to obtain a password. **Never commit, paste or share this file, and never enter real workplace data.**

To use real Gemini, run `configure.py --gemini` and enter an API key at the hidden prompt, or set `AGENT_MODE=gemini`, `GEMINI_API_KEY` and `GEMINI_MODEL` in your private .env. The bundled example selects `gemini-3.5-flash-lite`; choose a function-calling model supported by your account. Restart the server. `CHECK.bat` makes one billable planning request without creating an IT ticket or access change.

On a fresh Windows setup, `SETUP.bat` also installs dependencies and configures Gemini. It rotates the demo passwords and internal token. If you already have a working .env, keep your existing configuration. `START.bat` launches the project.

## Demo walkthrough

1. Sign in as E001 (Rahul, Engineering). Submit: “I need VPN and GitHub read access to work remotely. My keyboard stopped working; please raise a ticket.”
2. The ticket executes, while the two access requests wait for review. Expand Execution trace to see the plan and policy decisions.
3. Sign in as manager in a separate tab using PASSWORD_manager. Approve one request and reject the other. Inspect the employee's Access tab; only the approved change is applied.
4. As Rahul, request Figma read access. The department policy denies access before approval.
5. Use Follow-up to look up the latest ticket. The memory is scoped to the employee's latest successfully created or inspected ticket.
6. Use the auditor account to inspect the audit chain; the admin account can resolve tickets. Pending approval state survives server restart, although login sessions must be renewed.

## Evaluation

The original 20-case offline suite and 52-case templated benchmark are useful regression checks. They do not establish live LLM accuracy.

The new **60-case robustness suite** covers normal requests, multiple actions, spelling mistakes and Hinglish, ambiguity, policy violations, and attempts to influence approval. It uses the same planning boundary and policy evaluation as the request workflow. Matching is independent of action ordering and rejects missing or extra actions. The runner discovers real MCP schemas but never executes business tools.

With AgentGuard running, open a second PowerShell in the repository:

```powershell
# Local regression tests (no provider API calls).
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m tests.evaluate

# Offline robustness baseline. Some cases intentionally exceed the router's capabilities.
.\.venv\Scripts\python.exe -m tests.robustness

# Live Gemini smoke test (requires API key; billable).
.\.venv\Scripts\python.exe -m tests.robustness --live --limit 5

# Full suite, with a configurable gap between cases.
.\.venv\Scripts\python.exe -m tests.robustness --live --delay 2
```

Reports are saved under `data/evals/` as JSON and CSV. The report separates pre-planner policy screening from model-routed cases and includes exact case accuracy, tool selection, required argument fields, policy decisions, latency, token usage when returned, and optional cost estimates. Configure `INPUT_USD_PER_MILLION` and `OUTPUT_USD_PER_MILLION` with the actual provider billing rates to include an estimate. Missing usage is not zero cost.

See [evaluation methodology and results](docs/ROBUSTNESS_RESULTS.md) for the measured offline and live baselines. A local run using Gemini 3.5 Flash-Lite passed **55/60 cases (91.7% overall)**, including **43/48 model-routed cases (89.6%)**. After the fixes, all five previously failing cases passed in a targeted local live-mode retest (four clarified before the planner, one routed to Gemini). A fresh full run is needed to measure updated overall live accuracy. API failures count as failures and are classified without recording provider messages. A strict run returns a nonzero exit code if any case differs from its expected outcome. The current 46-test local regression suite also covers guardrail false positives involving incident wording, dev work and admin-team context while preserving the approval boundary.

To retest individual cases, use repeatable case IDs, for example:

```powershell
.\.venv\Scripts\python.exe -m tests.robustness --live --case typos_and_hinglish-02 --case ambiguous-01 --case ambiguous-03 --case ambiguous-05 --case ambiguous-10
```

## Security and limitations

- Local use is the default. The opt-in public demo is a shared fictional sandbox, not a production IT deployment. It uses short-lived demo sessions and process-local request limits, not tenant isolation or a global provider spending cap.
- Requests are screened and common secret formats are redacted before planning and storage. Heuristic filters can miss secrets and do not replace policy validation.
- A process-local limit of ten sign-in attempts per client per minute slows repeated login attempts. It resets on API restart and is not a distributed or production identity system.
- The planning boundary asks for missing or invalid ticket references and unsupported access targets, and checks that proposed ticket, employee and catalog references match the request. These reference checks are heuristic. Policy validation checks the selected tool, typed arguments, catalog and department. The MCP server verifies the stored plan and exact approval again. The model cannot approve its own changes.
- Reads and writes are simulated. Batch actions are independent, not an atomic transaction. The planner does not recursively replan from tool results.
- The audit chain detects internal inconsistencies. A database owner could rewrite or truncate the entire chain; no external audit anchor is provided.
- MCP SDK 1.x is deliberately pinned for compatibility with the working architecture. Upgrading to a major SDK version requires migration and regression testing.

## Development

The backend is in `agentguard/`; React source is in `ui/main.tsx`. Run `npm ci` and `npm run build` from `ui/` to rebuild the bundled JavaScript. CSS is in `agentguard/static/`.

Docker users should first create .env with `configure.py`, then run `docker compose up --build` with default ports. Optional LangSmith tracing can send traces to an external service; it is off by default.

For design references see [reference review](docs/REFERENCE_REVIEW.md). Earlier test evidence is in [test results](docs/TEST_RESULTS.md).
