from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

from .safety import sanitize_text
from .schemas import AiBriefRequest


XAI_RESPONSES_URL = "https://api.x.ai/v1/responses"
DEFAULT_XAI_MODEL = "grok-4.3"


def load_local_env() -> None:
    env_path = Path.cwd() / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _extract_output_text(payload: dict[str, Any]) -> str:
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    parts: list[str] = []
    for item in payload.get("output", []) or []:
        for content in item.get("content", []) or []:
            text = content.get("text") or content.get("content")
            if isinstance(text, str):
                parts.append(text)
    if parts:
        return "\n".join(parts)
    if payload.get("choices"):
        choice = payload["choices"][0]
        message = choice.get("message", {})
        if isinstance(message.get("content"), str):
            return message["content"]
    return ""


async def build_xai_brief(request: AiBriefRequest) -> dict[str, Any]:
    load_local_env()
    api_key = os.getenv("XAI_API_KEY")
    if not api_key:
        return {
            "enabled": False,
            "model": os.getenv("XAI_MODEL", DEFAULT_XAI_MODEL),
            "brief": "XAI_API_KEY is not configured. Deterministic analysis is still available.",
        }

    model = os.getenv("XAI_MODEL", DEFAULT_XAI_MODEL)
    ticket = request.ticket.model_dump()
    analysis = request.analysis.model_dump()
    prompt = {
        "ticket": {
            "ticket_id": ticket.get("ticket_id"),
            "complaint": ticket.get("complaint"),
            "language": ticket.get("language"),
            "channel": ticket.get("channel"),
            "user_type": ticket.get("user_type"),
        },
        "analysis": analysis,
    }
    payload = {
        "model": model,
        "input": [
            {
                "role": "system",
                "content": (
                    "You are an internal fintech support QA reviewer. Give a concise analyst note only. "
                    "Do not ask for PIN, OTP, password, full card number, or private credentials. "
                    "Do not promise refunds, reversals, account unblocks, or recovery."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Review this deterministic FinQuery ticket analysis and provide at most three short bullets: "
                    "one evidence check, one safety check, and one operational caution.\n"
                    + json.dumps(prompt, ensure_ascii=False)
                ),
            },
        ],
        "temperature": 0.1,
        "max_output_tokens": 180,
    }

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                XAI_RESPONSES_URL,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            text = _extract_output_text(response.json())
    except httpx.HTTPError as exc:
        return {
            "enabled": True,
            "model": model,
            "brief": "xAI brief unavailable; deterministic analysis returned safely.",
            "error": exc.__class__.__name__,
        }

    return {
        "enabled": True,
        "model": model,
        "brief": sanitize_text(text.strip() or "xAI returned an empty brief."),
    }
