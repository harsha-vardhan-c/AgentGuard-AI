# Repository review and feature extraction

Three public repositories were reviewed through GitHub's source API after direct git clone attempts failed with a workspace network certificate error. This is a targeted source inspection, not a full clone or execution of the references. No repository code was copied into AgentGuard AI. The API provided tree identifiers (tree SHA, not commit SHA).

## IT-Support-Agent
https://github.com/samir-j/IT-Support-Agent
- Default branch: main; inspected tree 0500a0ba880f374f6e611853522d0a5f64c3e85a.
- License: BSD-2-Clause (LICENSE inspected).
- Files: backend/agents/orchestrator.py, backend/agents/ticket_agent.py, backend/routers/tickets.py, backend/models/__init__.py, backend/routers/chat.py.
- Orchestrator contains conditional graph routing, retrieval, troubleshooting, ticket creation and response. Ticket agent creates unique identifiers and statuses, escalates low-confidence or high-priority cases. Ticket routes scope queries to the requester and enforce role checks.
- **Extracted patterns:** separate plan/execute/response, persistent tickets, high-priority escalation, employee-scoped ticket reads.
- **Omitted:** RAG and multiple specialists (existing PaperPilot covers retrieval), confidence scores without a measured signal, separate React build, PostgreSQL.

## SmartDesk-AI
https://github.com/lukoplt/SmartDesk-AI
- Default branch: main; inspected tree d01aa4b663900e24ceac6d6583bd24425087d42f.
- GitHub reports no declared license; do not redistribute its ZIP, prompts, screenshots or documentation.
- Accessible tracked text: architecture.md, design-document.md, knowledge/helpdesk-ticket-playbook.md, knowledge/software-access-catalog.md, knowledge/it-policies-reference.md.
- This is a Microsoft Copilot Studio/Dataverse design, not a directly reusable Python project. The binary solution archive was listed but not opened; the source connector is text-only.
- Playbook describes MCP-backed ticket creation with schema inspection and persistence read-back before confirming success. Access catalog separates allowed software, eligibility, required approvals and prohibited resources.
- **Extracted ideas:** synthetic catalog, explicit permission levels and department eligibility, MCP discovery, verified tool results, ticket/access workflows.
- **Omitted:** proprietary M365 environment, six connected agents, OAuth claims, any copied policy text.

## AgentGate
https://github.com/MARKSOC-180/agentgate
- Default branch: main; inspected tree 127ca487d5f2d4ac5819f166c5d3cab411c16386.
- License: Apache-2.0 (LICENSE inspected).
- Files: agentgate/policy.py, agentgate/approvals.py, agentgate/audit.py, agentgate/gateway.py, agentgate/mcp_proxy.py, tests/test_approvals.py, tests/test_audit.py.
- Policy checks tool allow/deny lists and authorization before invocation. Approval storage tracks pending and decided states; the gateway checks authorization before dispatch. MCP proxy intercepts tool calls. Audit hashes use canonical serialized event data and prior hash; tests alter or remove records and verify detection.
- **Extracted patterns:** default-deny policy, approval states, pre-execution enforcement, exact-action binding, recorded blocks, tamper detection, regression tests.
- **AgentGuard implementation differs:** domain-specific FastMCP server rather than general-purpose MCP proxy, SQLite transaction and single-use state transition, explicit request action hash attached to reviewer event, separate human review endpoint, deterministic evidence-based response.
- **Omitted:** broad arbitrary tool proxying, enterprise compliance certainties, external identity providers, cost metering prices, remote anchors and all proprietary assets.

## How to obtain the references yourself

On a machine with GitHub network access:
```
git clone --depth 1 https://github.com/samir-j/IT-Support-Agent.git
git clone --depth 1 https://github.com/lukoplt/SmartDesk-AI.git
git clone --depth 1 https://github.com/MARKSOC-180/agentgate.git
```
Review each upstream license before reusing any code. These commands do not need to be run to use AgentGuard AI.

## API references
- MCP Python SDK: https://github.com/modelcontextprotocol/python-sdk
- Gemini function calling: https://ai.google.dev/gemini-api/docs/function-calling
