# LeadFlow: agentic lead automation
Capture -> Qualify -> Store -> Score -> Act, with human handover. Python 3.10+, no packages to install.

## Run
1. Copy `.env.example` to `.env` and put your free Groq key in `LLM_API_KEY`.
2. `python evaluate.py` (compares rules baseline, prompt v1, prompt v2; about 7 minutes on the free tier).
3. `python app.py`, open http://localhost:8000
4. In a second terminal: `python demo.py`

## Webhooks
`POST /webhook/website` `{"submission_id","name","email","phone","instagram","message"}`
`POST /webhook/instagram` `{"message_id","sender":{"username","name"},"message"}`
Comments and lead forms use the same endpoint (`comment` / `comment_id` also accepted).

## Stack
- Python standard library + SQLite: runs on any laptop, no Docker or local model.
- Hosted open-weight model (`openai/gpt-oss-20b` on Groq): free, no local storage. Any OpenAI-compatible endpoint works.
- A plain pipeline instead of an agent framework: the flow is fixed, so code is easier to test and audit.

## Design
The LLM only extracts facts. Code decides score, route, status changes and message text.
This is the injection defence: the model cannot send messages or set a score.
See `docs/workflow.md`, `docs/scoring_rubric.md`, `docs/prompts.md`.

## Reliability
- De-duplication on email, phone (last 10 digits) or Instagram handle.
- Idempotency on message/submission id (payload hash if absent); identical messages are not sent twice.
- LLM: 30 s timeout, 3 attempts, schema repair, then error queue and human handover. Never silently Cold.
- CRM writes retry 3 times. Delivery retries 3 times, then error queue (`errors` table). Test with `FAIL_DELIVERY=1`.
- Webhook failures return 500 and are logged; the sender can retry safely.

## Assumptions
- Follow-ups and Instagram are simulated (logged in `activity`): Meta API needs business approval.
- The meeting link is a fixed Teams/Meet booking link; slots are pre-approved in `config.py`. No calendar API.
- Max 3 automated messages per lead (booking confirmation and opt-out notice excluded). Max 2 clarifying questions, asked once.
- An incomplete lead is scored conservatively at once and stays there if there is no reply.
- Confidence below 0.6 goes to a human. Confidence is model-reported and not calibrated.
- Synthetic data only. Logs mask email and phone.

## AI assistance
Built with AI coding assistants (ChatGPT for initial planning, Claude for code and documents).
