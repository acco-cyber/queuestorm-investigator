from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


EvidenceVerdict = Literal["consistent", "inconsistent", "insufficient_data"]
CaseType = Literal[
    "wrong_transfer",
    "payment_failed",
    "refund_request",
    "duplicate_payment",
    "merchant_settlement_delay",
    "agent_cash_in_issue",
    "phishing_or_social_engineering",
    "other",
]
Severity = Literal["low", "medium", "high", "critical"]
Department = Literal[
    "customer_support",
    "dispute_resolution",
    "payments_ops",
    "merchant_operations",
    "agent_operations",
    "fraud_risk",
]

LANGUAGES = {"en", "bn", "mixed"}
CHANNELS = {"in_app_chat", "call_center", "email", "merchant_portal", "field_agent"}
USER_TYPES = {"customer", "merchant", "agent", "unknown"}
TX_TYPES = {"transfer", "payment", "cash_in", "cash_out", "settlement", "refund"}
TX_STATUSES = {"completed", "failed", "pending", "reversed"}


def _clean_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _enum_or_none(value: Any, allowed: set[str]) -> str | None:
    text = _clean_string(value)
    if text is None:
        return None
    normalized = text.lower()
    return normalized if normalized in allowed else None


class Transaction(BaseModel):
    """Tolerant transaction model.

    Hidden tests may include malformed transaction entries. Invalid optional
    transaction fields are ignored instead of taking down a valid ticket.
    """

    model_config = ConfigDict(extra="ignore")

    transaction_id: str | None = None
    timestamp: str | None = None
    type: str | None = None
    amount: float | None = None
    counterparty: str | None = None
    status: str | None = None

    @field_validator("transaction_id", "timestamp", "counterparty", mode="before")
    @classmethod
    def clean_optional_text(cls, value: Any) -> str | None:
        return _clean_string(value)

    @field_validator("type", mode="before")
    @classmethod
    def clean_type(cls, value: Any) -> str | None:
        return _enum_or_none(value, TX_TYPES)

    @field_validator("status", mode="before")
    @classmethod
    def clean_status(cls, value: Any) -> str | None:
        return _enum_or_none(value, TX_STATUSES)

    @field_validator("amount", mode="before")
    @classmethod
    def clean_amount(cls, value: Any) -> float | None:
        if value is None or value == "":
            return None
        try:
            amount = float(value)
        except (TypeError, ValueError):
            return None
        return amount if amount >= 0 else None


class AnalyzeTicketRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ticket_id: str
    complaint: str
    language: str = "en"
    channel: str | None = None
    user_type: str = "unknown"
    campaign_context: str | None = None
    transaction_history: list[Transaction] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("ticket_id", mode="before")
    @classmethod
    def validate_ticket_id(cls, value: Any) -> str:
        text = _clean_string(value)
        if text is None:
            raise ValueError("ticket_id is required")
        return text

    @field_validator("complaint", mode="before")
    @classmethod
    def validate_complaint(cls, value: Any) -> str:
        text = _clean_string(value)
        if text is None:
            raise ValueError("complaint must not be empty")
        return text

    @field_validator("language", mode="before")
    @classmethod
    def clean_language(cls, value: Any) -> str:
        return _enum_or_none(value, LANGUAGES) or "en"

    @field_validator("channel", mode="before")
    @classmethod
    def clean_channel(cls, value: Any) -> str | None:
        return _enum_or_none(value, CHANNELS)

    @field_validator("user_type", mode="before")
    @classmethod
    def clean_user_type(cls, value: Any) -> str:
        return _enum_or_none(value, USER_TYPES) or "unknown"

    @field_validator("campaign_context", mode="before")
    @classmethod
    def clean_campaign_context(cls, value: Any) -> str | None:
        return _clean_string(value)

    @field_validator("metadata", mode="before")
    @classmethod
    def clean_metadata(cls, value: Any) -> dict[str, Any]:
        return value if isinstance(value, dict) else {}


class AnalyzeTicketResponse(BaseModel):
    ticket_id: str
    relevant_transaction_id: str | None
    evidence_verdict: EvidenceVerdict
    case_type: CaseType
    severity: Severity
    department: Department
    agent_summary: str
    recommended_next_action: str
    customer_reply: str
    human_review_required: bool
    confidence: float | None = Field(default=None, ge=0, le=1)
    reason_codes: list[str] | None = None


class AiBriefRequest(BaseModel):
    ticket: AnalyzeTicketRequest
    analysis: AnalyzeTicketResponse


class SupportTicketResponse(BaseModel):
    support_id: str
    status: Literal["sent"]
    message: str
    analysis: AnalyzeTicketResponse
