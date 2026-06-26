from __future__ import annotations

import re

from .schemas import AnalyzeTicketResponse


FORBIDDEN_REQUEST_PATTERNS = [
    re.compile(r"\b(?:share|send|provide|tell|enter|give)\s+(?:us\s+|me\s+)?(?:your\s+)?(?:pin|otp|password)\b", re.I),
    re.compile(r"\bfull\s+card\s+number\b", re.I),
]

UNAUTHORIZED_PROMISE_PATTERNS = [
    re.compile(r"\bwe\s+will\s+refund\s+you\b", re.I),
    re.compile(r"\byour\s+money\s+has\s+been\s+returned\b", re.I),
    re.compile(r"\bwe\s+(?:have\s+)?reversed\s+the\s+transaction\b", re.I),
    re.compile(r"\byour\s+account\s+is\s+unblocked\b", re.I),
    re.compile(r"\bwe\s+recovered\s+your\s+account\b", re.I),
]

THIRD_PARTY_PATTERNS = [
    re.compile(r"\bcall\s+(?:this|that)\s+(?:personal\s+)?number\b", re.I),
    re.compile(r"\bcontact\s+this\s+agent\s+privately\b", re.I),
]


def sanitize_text(text: str) -> str:
    safe = text
    lowered = safe.casefold()
    if "do not share" not in lowered and "never ask" not in lowered:
        for pattern in FORBIDDEN_REQUEST_PATTERNS:
            safe = pattern.sub("use official support channels", safe)
    for pattern in UNAUTHORIZED_PROMISE_PATTERNS:
        safe = pattern.sub("our team will review the case through official channels", safe)
    for pattern in THIRD_PARTY_PATTERNS:
        safe = pattern.sub("contact official support channels", safe)
    return re.sub(r"\s+", " ", safe).strip()


def sanitize_response(response: AnalyzeTicketResponse) -> AnalyzeTicketResponse:
    return response.model_copy(
        update={
            "agent_summary": sanitize_text(response.agent_summary),
            "recommended_next_action": sanitize_text(response.recommended_next_action),
            "customer_reply": sanitize_text(response.customer_reply),
        }
    )


def has_unsafe_customer_reply(text: str) -> bool:
    lowered = text.casefold()
    asks_secret = any(pattern.search(text) for pattern in FORBIDDEN_REQUEST_PATTERNS)
    safe_warning = "do not share" in lowered or "never ask" in lowered
    unauthorized = any(pattern.search(text) for pattern in UNAUTHORIZED_PROMISE_PATTERNS)
    suspicious_third_party = any(pattern.search(text) for pattern in THIRD_PARTY_PATTERNS)
    return (asks_secret and not safe_warning) or unauthorized or suspicious_third_party

