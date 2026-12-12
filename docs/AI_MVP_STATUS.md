# AI MVP status and remediation plan

## Current verified state

| Capability | Classification | Evidence / action |
|---|---|---|
| Eligibility matching, prices, APCI and voucher rules | Functional deterministic backend service, not an AI agent | `EligibilityEngine` is called by `/api/eligibility/evaluate`; it uses curator-approved rules. |
| Funding simulation and matching | Functional deterministic backend service, not an AI agent | API and SQLite-backed funding lines/allocations exist. |
| Patient Support Agent | Implemented real LLM execution path, currently blocked in this environment | `PatientSupportAgent` retrieves real patient context, calls OpenAI Responses, persists a run trace and messages. `OPENAI_API_KEY` is absent, and the endpoint returns HTTP 503 without fabricating a reply. |
| Counter prescription text recognition | Deterministic catalog matcher; not OCR or an LLM agent | Mock binary-image fallback was removed. Arbitrary prescription-image OCR is not implemented and must not be claimed. |
| Knowledge-rule curation | Functional human workflow, not an AI extraction agent | Draft/approval endpoints use SQLite and curator status. |
| Trust evaluation | Functional deterministic regression checks, not an AI agent | The endpoint now executes checks against the engine rather than returning hardcoded passing cases. |

## Agent contract: Patient Support Agent

- **Role:** Explain a patient’s already-verified case status in French, Derja, or Arabic.
- **Boundary:** It cannot prescribe, decide eligibility, calculate benefits, or promise aid. Deterministic services remain authoritative.
- **Tool:** `get_patient_context` is executed server-side before each model call and its invocation is recorded in the run trace.
- **Context:** Pseudonymous patient facts, active consent, vouchers, and the patient message only.
- **Persistence:** The patient message, assistant message, agent run ID, model name, provider response ID, status, and tool trace are saved locally.
- **Failure behaviour:** Missing key/SDK or provider failure produces an explicit `503 agent_unavailable`; no generated or canned response is returned.

## Activation and end-to-end verification

1. Create a project API key with the chosen LLM provider and set `OPENAI_API_KEY` in the backend environment. Optionally set `SANAD_AGENT_MODEL` to an enabled model.
2. Start the backend and send a patient message through the Patient Tracker.
3. Verify HTTP 200, `run.status=completed`, a nonempty `provider_response_id`, and `tools_invoked=["get_patient_context"]`.
4. Reload the tracker and verify both persisted messages and the matching run ID.
5. Run negative checks: revoke consent, send malformed input, use an invalid patient, remove the key, and force a provider error. Each must return an honest error with no fake answer.
6. Use Playwright to exercise the complete browser journey at desktop, tablet, and mobile sizes; save screenshots and record accessibility results before release.

## Remaining required work before production

- Provision a real API key and perform a recorded live-model test; this is blocked by missing credentials in the current environment.
- Add real image OCR/vision only after selecting a provider, consent policy, retention rule, and evaluation set. Do not reintroduce a fallback prescription.
- Add browser automation and visual/accessibility checks; none has yet been run in this workspace.
- Validate all Tunisia-specific program claims with real owners before using seed data with patients.
