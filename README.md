# Windows Gemini setup
Extract into a fresh folder. Stop the old server with Ctrl+C. Run SETUP.bat once with Python 3.12 installed. Enter a fresh API key at the hidden prompt. Setup replaces demo passwords and the internal token. Get your E001 password from .env. Keep that file private. Use START.bat for later launches. With the app running, CHECK.bat makes one live Gemini planning request, potentially billable, without changing tickets or access. Expect PASS and list_catalog. The setup selects gemini-3.5-flash-lite. Revoke any exposed provider key separately.

Old data is not imported. Use the instructions below only for manual offline setup or development. Browser checks and benchmark results in docs refer to the previous UI build. The Python suite was rerun for this update. Windows launchers and live Gemini await local verification.

# AgentGuard AI • Governed IT service desk

A local simulator with a React/TypeScript interface, FastAPI, LangGraph checkpoints, seven MCP tools and synthetic staff data. Up to six independent actions per message. No access to real company infrastructure.

![Tested workspace](docs/Workspace.png)

## Windows quick start

Extract the archive, open the AgentGuard directory in PowerShell, and run

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe configure.py
    .\.venv\Scripts\python.exe run.py

Open http://127.0.0.1:8000. API documentation is at /docs. Port 8001 is used by the internal MCP server. Close with Ctrl+C. No Node installation required for normal use. Setup generates a private .env file containing random local passwords. Read it in VS Code. Keep .env and the data folder private. Start fresh without copying an older database or secrets.

## Demo walkthrough

1. Choose E001 and use PASSWORD_E001 from .env. Click Onboarding and Run agent. Three access actions wait for review. The laptop ticket completes separately. Expand Execution trace to inspect decisions, timings and read-back checks.
2. Select Follow-up and Run agent. The server retrieves this employee's latest successfully created or inspected ticket. Memory is scoped to this specific follow-up, without full chat recall.
3. Open a separate tab as manager using PASSWORD_manager. Inspect each action. Approve GitHub, reject VPN and leave Power BI pending. Review expires after 15 minutes. Return to E001 and open Access. Workspace data refreshes every three seconds.
4. Stop and restart the server. Sign in again as manager to finish the pending action. Sessions expire after one hour or an API restart. Workflow state persists independently.
5. Log in as admin using PASSWORD_admin to resolve tickets. The audit account with PASSWORD_audit has read-only event verification. E002 is in Design and cannot request Engineering repository access. E003 is Finance. E004 is an IT employee without admin rights.

## Model and evaluation

Default demo mode uses a deterministic router. To enable real Gemini function calls, edit .env and restart. Set AGENT_MODE=gemini, GEMINI_API_KEY and GEMINI_MODEL to a function-calling model available on your account. The bundled model ID is an example. Request text and tool declarations are sent to Google in this mode. Use synthetic data only. Optional INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION rates enable an approximate token-based cost in the trace. Provider billing may differ. Planning latency and token counts belong to the first action of each batch so they are counted once.

With the app running, open a second PowerShell in the same folder.

    .\.venv\Scripts\python.exe -m tests.benchmark
    .\.venv\Scripts\python.exe -m tests.benchmark --live --limit 3

The second command requires a key and may incur charges. Omit --limit to evaluate the full set. It obtains live schemas and compares selected tools, specified fields and decisions without executing business actions. Four blocked prompts are pre-screened. The fixture includes repeated tasks across four roles in the employee directory. It measures routing and policy, not overall task completion or unseen-prompt accuracy. The live run is opt-in. Run project tests separately using

    .\.venv\Scripts\python.exe -m pytest -q

## Design

FastAPI derives employee identity from a signed JWT. The planner uses live MCP tool discovery. One model call can propose multiple independent functions. Each proposal gets its own request ID and LangGraph thread. A policy node validates normalized arguments against Pydantic schemas. Sensitive actions interrupt the graph. Only the manager API can resume it. The MCP server checks the saved action, bound approval, expiry and policy again, then commits the synthetic operation and audit event together. A read-back node records verification. Two bounded attempts tolerate lost responses. The employee can retry an authorized request without repeating a committed operation. The UI renders persisted outcomes. It polls the event history and does not stream model reasoning.

## Limitations

This is a local, single-team simulation. All managers are represented by one manager account. Credentials are stored in a local .env file. The API uses a process-local signing key and one worker. Run on loopback only. There is no enterprise identity provider, tenant isolation, rate limiting or external audit anchor. A database owner could rewrite or truncate the chain. A crash between separate business and graph checkpoint writes can require manual recovery. A batch is not atomic. The planner does not recursively replan based on tool results. Demo parsing is intentionally narrow. Verify the proposed resource before approval. Input redaction and screening are heuristic. No actual software permissions are modified.

## Development and packaging

React source is in ui/main.tsx. Run npm ci then npm run build inside ui to rebuild the bundled JS. CSS lives in agentguard/static. The backend and graph are in agentguard. Optional LangSmith tracing uses the LangGraph environment variables LANGSMITH_TRACING=true and LANGSMITH_API_KEY. This sends traces to an external service. It is disabled by default and has not been validated here. Local traces work without it.

Docker users should generate .env first with configure.py, then run docker compose up --build. Keep both ports at their defaults for Docker. See docs/REFERENCE_REVIEW.md for earlier repository analysis. See docs/TEST_RESULTS.md for tested scope.
