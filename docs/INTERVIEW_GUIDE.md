# Explaining AgentGuard

Start with an example. An employee reports an overheating laptop and requests three software permissions. The ticket can be created independently while a manager makes separate decisions about each permission.

- Where is the AI? In Gemini mode the provider chooses named tool calls and arguments from discovered declarations. Demo mode uses Python rules. One proposal batch can contain up to six independent actions.
- Why LangGraph? Each request has a checkpointed policy, review, execution and verification flow. interrupt pauses the review node. A manager decision resumes that thread through Command. SQLite persists state across API restarts.
- Who authorizes? Python policy and the MCP server. The model has no reviewer endpoint or internal capability in its function declarations.
- What about duplicate clicks? Review status is checked inside a database transaction. A completed action returns the saved result when called again with the same request ID and arguments. Submitting a new equivalent message creates a separate request.
- How does memory work? A follow-up uses the signed-in employee's most recent successful ticket create or status result.
- How is evidence checked? The event chain links SHA-256 hashes. Internal verification detects changed entries and missing interior events. A trusted external checkpoint is needed to detect full history replacement.
- What was measured? Explain offline routing tests separately from end-to-end tests and live provider evaluation. Never present the demo fixture as Gemini accuracy.

For a demo, keep one tab open as the employee and another as the manager. Show a pending action before approval, then show the employee access list and the audit event after approval.
