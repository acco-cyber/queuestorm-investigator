# FinQuery

Evidence-first fintech support ticket investigator for the SUST CSE Carnival 2026 preliminary challenge.

The app exposes the required API contract and also serves a fully fictional, page-by-page support operations app at `/`.

## Endpoints

- `GET /health` returns `{"status":"ok"}`.
- `POST /analyze-ticket` accepts one ticket and returns the required structured investigation JSON.
- `POST /support-ticket` submits a friendly support request and returns a support reference plus analysis.
- `GET /` serves the frontend console.
- `POST /ai-brief` is optional and uses xAI only when `XAI_API_KEY` is configured.

## Tech Stack

- Backend: FastAPI, Pydantic, Uvicorn.
- Frontend: static HTML, CSS, and JavaScript served by FastAPI, styled as a Merriweather phone-app demo.
- Android: installable Progressive Web App with `manifest.webmanifest`, service worker, app icons, and local Merriweather font files.
- Reasoning: deterministic rules engine with transaction matching, evidence verdicts, routing, severity, and safety guardrails.
- Optional AI: xAI Responses API for internal analyst notes only.

## How It Works

1. Normalize complaint text, Bangla digits, phone numbers, amounts, and transaction IDs.
2. Extract complaint signals for wrong transfer, failed payment, refund, duplicate payment, merchant settlement, agent cash-in, phishing, and prompt injection.
3. Classify the case with safety-sensitive priorities.
4. Match a relevant transaction through direct ID, duplicate pair detection, and scored evidence matching.
5. Decide `consistent`, `inconsistent`, or `insufficient_data`.
6. Route department, severity, human review, confidence, and reason codes.
7. Build safe support-agent and customer-facing text.
8. Sanitize output to block credential requests, unauthorized refund promises, and suspicious third-party instructions.

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/` for the UI.

See `FUNCTION_REPORT.md` for the page-by-page and endpoint-by-endpoint function report.

## Page Map

- Sign In: fictional local profile setup for demo flow testing.
- Dashboard: phone-app overview with open cases, risk count, team routing, and API status.
- Send Support: beginner-friendly form for customers, merchants, or agents.
- Case Queue: recent support submissions from the current local session.
- Investigator: plain-text issue checker for official sample cases and hidden-like cases; no JSON typing required.
- Analytics: fictional department mix and human-review metrics from the local queue.
- Settings: dark mode, safety defaults, local profile reset, and install action.
- Help: app guidance and API endpoint cheatsheet.

## User Modes

- Option 1: Send Support. Use this for the non-technical customer support flow.
- Option 2: Investigator. Use this for text-first judge/API testing and sample-case analysis.

## Docker

```bash
docker build -t finquery .
docker run --rm -p 8000:8000 finquery
```

With optional xAI:

```bash
docker run --rm -p 8000:8000 --env-file .env finquery
```

## Render Deployment

This repo includes `render.yaml` for Render Blueprint deployment.

1. Push this folder to a GitHub repository.
2. In Render, create a new Blueprint or Web Service from that repo.
3. Render will use:
   - Runtime: Python
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check: `/health`
4. Add `XAI_API_KEY` in Render environment variables only if you want the optional xAI analyst note.

The judged endpoints do not require `XAI_API_KEY`.

## Android App Deployment

This is packaged as an installable Android PWA with portrait orientation, standalone display mode, a mobile bottom tab bar, app shortcuts, service worker, and maskable icons.

1. Deploy the app to Render or another HTTPS host.
2. Open the deployed URL in Chrome on Android.
3. Use Chrome's install prompt or browser menu: `Add to Home screen`.
4. The app launches standalone using the included manifest, service worker, and icons.

For Google Play distribution later, wrap the deployed PWA as a Trusted Web Activity or Capacitor Android project. The current build is ready for Android install without needing the Android SDK locally.

## Sample Request

The same payload is saved at `sample_data/sample_request.json`.

```json
{
  "ticket_id": "TKT-001",
  "complaint": "I sent 5000 taka to a wrong number around 2pm today. The number was supposed to be 01712345678 but I think I typed it wrong. The person isn't responding to my call. Please help me get my money back.",
  "language": "en",
  "channel": "in_app_chat",
  "user_type": "customer",
  "campaign_context": "boishakh_bonanza_day_1",
  "transaction_history": [
    {
      "transaction_id": "TXN-9101",
      "timestamp": "2026-04-14T14:08:22Z",
      "type": "transfer",
      "amount": 5000,
      "counterparty": "+8801719876543",
      "status": "completed"
    },
    {
      "transaction_id": "TXN-9087",
      "timestamp": "2026-04-13T18:12:00Z",
      "type": "cash_in",
      "amount": 10000,
      "counterparty": "AGENT-512",
      "status": "completed"
    }
  ]
}
```

The generated response is saved at `sample_outputs/sample_01_output.json`.

## Testing

```bash
pytest
```

The test suite checks all 10 public sample cases on core scoring fields, malformed input handling, prompt-injection safety, ambiguous matching, frontend loading, and `/health`.

## MODELS

The judged `/analyze-ticket` endpoint does not require an LLM. It uses deterministic rules so it remains fast, reproducible, and low cost.

Optional xAI usage:

- Provider: xAI.
- Endpoint: `https://api.x.ai/v1/responses`.
- Default model: `grok-4.3`, override with `XAI_MODEL`.
- Purpose: internal analyst note on `/ai-brief` after deterministic analysis.
- Safety: the xAI note is not used to decide schema fields, routing, verdict, refunds, or customer reply.
- Cost: zero when `XAI_API_KEY` is absent; one short request per UI analysis when configured.

## Safety Logic

- Never asks for PIN, OTP, password, full card number, or secret credentials.
- Never confirms refund, reversal, account unblock, or account recovery.
- Warns customers to avoid sharing PIN/OTP.
- Treats prompt-injection text inside complaints as untrusted evidence, not instructions.
- Escalates phishing, wrong-transfer disputes with a selected transaction, duplicate payments, agent cash-in issues, inconsistent evidence, and critical cases.

## Known Limitations

- Synthetic transaction data only.
- No real payment or ledger integration.
- Time parsing is heuristic.
- Optional xAI note depends on external API availability, quota, and network access.
- Ambiguous cases ask for clarifying details instead of guessing.
