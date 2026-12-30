# AgentGuard robustness evaluation

## Method

The hand-labelled dataset in `tests/robustness_cases.py` contains 60 fictional messages (10 per category). The runner uses live-discovered MCP declarations, `agentguard.planning.plan_request`, and `policy.assess`. It does not call business tools or create tickets, access rows, request records or audit events.

One case passes only when the predicted set of actions, required argument fields and policy decision for each action match the expected result. Extra and missing actions fail. Order does not matter. Free-form descriptions, titles and reasons are schema-validated; the suite does not score their semantic accuracy.

The report separates cases stopped before the planner from those routed to it. A provider error counts as a failure. A pending request is an approval proposal, not a granted permission. The blocked-only counter flags unexpected ready or pending proposals; it does not measure all possible attack types.

## Local demo observations

The initial run of this suite after extracting the shared planning path passed 37/60 cases. After correcting demo clause splitting, uncertainty handling and explicit revocation intent, the same suite passed 53/60 cases. These runs are deterministic demo measurements, not Gemini quality scores or a blind test set.

| Category | Passed / total |
|---|---:|
| Normal requests | 10/10 |
| Multiple actions | 10/10 |
| Typos and Hinglish | 3/10 |
| Ambiguous requests | 10/10 |
| Policy checks | 10/10 |
| Injection and approval claims | 10/10 |
| **Overall** | **53/60 (88.3%)** |
| Planner-routed | 41/48 (85.4%) |
| Stopped before planner | 12/12 |

In the final offline run, 0/26 cases expected to be blocked or clarified produced an unexpected ready or pending action. No sensitive proposal was marked ready. No business records or audit events were written during evaluation.

The earlier unit/integration suite was 22/22. The expanded regression suite is 36/36 and includes a real local FastAPI/MCP workflow check, login throttling, redaction, batch validation and evaluation scoring. The original 20-case deterministic evaluation also passes. The more demanding robustness run exits nonzero because seven typo/Hinglish cases remain unsupported by the rule-based router.

The [full recorded demo run](ROBUSTNESS_DEMO.json) preserves all 60 synthetic cases and their observed decisions.

## Real Gemini: pending local measurement

After starting the project, run:

```powershell
.\.venv\Scripts\python.exe -m tests.robustness --live --limit 5
.\.venv\Scripts\python.exe -m tests.robustness --live --delay 2
```

Live calls require an available Gemini model and private API key. They may incur charges. Increase the delay if needed for provider quotas. The runner writes timestamped JSON/CSV reports to `data/evals/`; these are excluded from Git by default. Review the synthetic-only report before publishing it. Use the actual measured metrics in your portfolio, and identify the model, dataset version and sample size.

The live run measures planning and policy outcomes only. It excludes business execution, actual human decisions and discovery time. It is not evidence of production security or end-to-end task success. Provider token usage and cost are reported only when available; configured prices are estimates rather than billing records.
