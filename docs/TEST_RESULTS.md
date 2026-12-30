# Build verification

Linux, Python 3.12. Pytest passed 22 tests with one third-party deprecation warning. The suite covers policy, storage, tampering, authorization, mocked Gemini responses and real local MCP/HTTP integration including review after API restart. The demo benchmark matched 52/52 curated cases across synthetic identities. See EVAL_RESULTS.json and TEST_RUN.txt. This does not measure live Gemini accuracy.

Headless Chromium completed employee login, onboarding submission, manager approval and auditor verification view. Workspace.png was captured during the browser check. The React bundle built successfully and the TypeScript check passed.

Live Gemini, hosted LangSmith, Docker and Windows were not executed. No remote deployment was made.
