from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .ai_client import build_xai_brief
from .engine import analyze_ticket
from .schemas import AiBriefRequest, AnalyzeTicketRequest, AnalyzeTicketResponse, SupportTicketResponse


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
SAMPLE_CASE_PATH = BASE_DIR / "sample_data" / "SUST_Preli_Sample_Cases.json"
SUPPORT_QUEUE: list[dict[str, Any]] = []

app = FastAPI(
    title="FinQuery",
    version="1.0.0",
    description="Evidence-first fintech support ticket investigator with safe customer replies.",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.exception_handler(json.JSONDecodeError)
async def json_decode_handler(_: Request, __: json.JSONDecodeError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": "Malformed JSON body."})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    status_code = 422
    errors = exc.errors()
    if any(error.get("type") == "json_invalid" for error in errors):
        status_code = 400
    return JSONResponse(status_code=status_code, content={"error": "Invalid request body."})


@app.exception_handler(Exception)
async def generic_exception_handler(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "Internal analysis error."})


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/manifest.webmanifest", include_in_schema=False)
async def manifest() -> Response:
    return Response(
        (STATIC_DIR / "manifest.webmanifest").read_text(encoding="utf-8"),
        media_type="application/manifest+json",
    )


@app.get("/service-worker.js", include_in_schema=False)
async def service_worker() -> Response:
    return Response(
        (STATIC_DIR / "service-worker.js").read_text(encoding="utf-8"),
        media_type="application/javascript",
    )


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> Response:
    return Response(status_code=204)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze-ticket", response_model=AnalyzeTicketResponse)
async def analyze_ticket_endpoint(payload: AnalyzeTicketRequest) -> AnalyzeTicketResponse:
    return analyze_ticket(payload)


@app.post("/support-ticket", response_model=SupportTicketResponse, include_in_schema=False)
async def send_support_ticket(payload: AnalyzeTicketRequest) -> SupportTicketResponse:
    analysis = analyze_ticket(payload)
    support_id = f"FQ-{uuid4().hex[:8].upper()}"
    SUPPORT_QUEUE.insert(
        0,
        {
            "support_id": support_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "ticket": payload.model_dump(),
            "analysis": analysis.model_dump(),
        },
    )
    del SUPPORT_QUEUE[50:]
    return SupportTicketResponse(
        support_id=support_id,
        status="sent",
        message="Support request sent to the right team.",
        analysis=analysis,
    )


@app.get("/support-tickets", include_in_schema=False)
async def support_tickets() -> dict[str, Any]:
    return {"tickets": SUPPORT_QUEUE[:20]}


@app.get("/sample-cases", include_in_schema=False)
async def sample_cases() -> dict[str, Any]:
    if not SAMPLE_CASE_PATH.exists():
        return {"cases": []}
    return json.loads(SAMPLE_CASE_PATH.read_text(encoding="utf-8"))


@app.post("/ai-brief", include_in_schema=False)
async def ai_brief(payload: AiBriefRequest) -> dict[str, Any]:
    return await build_xai_brief(payload)
