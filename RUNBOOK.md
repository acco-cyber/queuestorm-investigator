# FinQuery Runbook

## Local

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

Windows one-click launcher:

```powershell
.\run_local_server.cmd
```

## Optional xAI

Create a local `.env` from `.env.example` and set `XAI_API_KEY`. Do not commit `.env`.

## Smoke Test

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/analyze-ticket \
  -H "Content-Type: application/json" \
  -d @sample_data/sample_request.json
```

For a single public sample, use the frontend at `http://localhost:8000/` or post one `cases[i].input` object to `/analyze-ticket`.

## Docker

```bash
docker build -t finquery .
docker run --rm -p 8000:8000 --env-file .env finquery
```

If no xAI key is provided, the judged `/analyze-ticket` endpoint still works because it uses deterministic rules.

## Render

The app is Render-ready through `render.yaml`.

Blueprint values:

```text
Runtime: Python
Build Command: pip install -r requirements.txt
Start Command: uvicorn app.main:app --host 0.0.0.0 --port $PORT
Health Check Path: /health
```

Deploy path:

1. Push the repository to GitHub.
2. Open Render and create a Blueprint from the repository, or create a Python Web Service manually with the values above.
3. Set `XAI_API_KEY` as a Render secret environment variable only if optional analyst notes are needed.
4. After deploy, test:

```bash
curl https://YOUR-SERVICE.onrender.com/health
curl -X POST https://YOUR-SERVICE.onrender.com/analyze-ticket \
  -H "Content-Type: application/json" \
  -d @sample_data/sample_request.json
```

## Android Install

After deploying to HTTPS:

1. Open the deployed URL in Android Chrome.
2. Tap Install when prompted, or use the browser menu and choose Add to Home screen.
3. Launch FinQuery from the home screen.

The PWA files are:

```text
/manifest.webmanifest
/service-worker.js
/static/icons/icon-192.png
/static/icons/icon-512.png
```
