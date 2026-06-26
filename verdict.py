from __future__ import annotations

import re
from dataclasses import dataclass, field

from .normalizer import (
    detect_language,
    extract_amounts,
    extract_counterparties,
    extract_phones,
    extract_transaction_ids,
    normalize_text,
)


@dataclass(slots=True)
class ComplaintSignals:
    normalized_text: str
    language: str
    amounts: list[float] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    counterparties: list[str] = field(default_factory=list)
    mentioned_transaction_ids: list[str] = field(default_factory=list)
    has_wrong_transfer: bool = False
    has_failed_payment: bool = False
    has_refund_request: bool = False
    has_duplicate_payment: bool = False
    has_merchant_settlement: bool = False
    has_agent_cash_in: bool = False
    has_phishing: bool = False
    has_balance_deducted: bool = False
    has_not_received: bool = False
    has_payment_context: bool = False
    has_prompt_injection: bool = False
    time_clues: dict[str, object] = field(default_factory=dict)

    @property
    def primary_amount(self) -> float | None:
        return self.amounts[0] if self.amounts else None


def _contains_any(text: str, phrases: list[str]) -> bool:
    return any(phrase in text for phrase in phrases)


def _extract_time_clues(text: str) -> dict[str, object]:
    clues: dict[str, object] = {}
    if "today" in text or "\u0986\u099c" in text:
        clues["relative_day"] = "today"
    if "yesterday" in text or "\u0997\u09a4\u0995\u09be\u09b2" in text:
        clues["relative_day"] = "yesterday"
    if "morning" in text or "\u09b8\u0995\u09be\u09b2" in text:
        clues["part_of_day"] = "morning"
    if "afternoon" in text or "evening" in text:
        clues["part_of_day"] = "afternoon"

    hour_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text)
    if hour_match:
        hour = int(hour_match.group(1))
        marker = hour_match.group(3)
        if marker == "pm" and hour != 12:
            hour += 12
        if marker == "am" and hour == 12:
            hour = 0
        clues["hour"] = hour
    return clues


def extract_signals(complaint: str, requested_language: str | None = None) -> ComplaintSignals:
    text = normalize_text(complaint)
    language = detect_language(complaint, requested_language)

    signals = ComplaintSignals(
        normalized_text=text,
        language=language,
        amounts=extract_amounts(complaint),
        phones=extract_phones(complaint),
        counterparties=extract_counterparties(complaint),
        mentioned_transaction_ids=extract_transaction_ids(complaint),
        time_clues=_extract_time_clues(text),
    )

    signals.has_wrong_transfer = _contains_any(
        text,
        [
            "wrong number",
            "wrong person",
            "wrong recipient",
            "typed it wrong",
            "sent to wrong",
            "by mistake",
            "reverse it",
            "\u09ad\u09c1\u09b2 \u09a8\u09ae\u09cd\u09ac\u09b0",
            "\u09ad\u09c1\u09b2 \u09ae\u09be\u09a8\u09c1\u09b7",
            "\u09ad\u09c1\u09b2 \u0995\u09b0\u09c7",
        ],
    )
    signals.has_failed_payment = _contains_any(
        text,
        [
            "failed",
            "fail",
            "unsuccessful",
            "not successful",
            "recharge failed",
            "app showed failed",
            "\u09ac\u09cd\u09af\u09b0\u09cd\u09a5",
            "\u09ab\u09c7\u0987\u09b2",
        ],
    )
    signals.has_refund_request = _contains_any(
        text,
        [
            "refund",
            "money back",
            "return my money",
            "changed my mind",
            "\u09ab\u09c7\u09b0\u09a4",
            "\u09b0\u09bf\u09ab\u09be\u09a8\u09cd\u09a1",
        ],
    )
    signals.has_duplicate_payment = _contains_any(
        text,
        [
            "twice",
            "double",
            "duplicate",
            "two times",
            "deducted twice",
            "charged twice",
            "\u09a6\u09c1\u0987\u09ac\u09be\u09b0",
        ],
    )
    signals.has_merchant_settlement = _contains_any(
        text,
        [
            "settlement",
            "settled",
            "sales have not been settled",
            "merchant portal",
            "merchant operations",
            "sales of",
        ],
    )
    signals.has_agent_cash_in = _contains_any(
        text,
        [
            "cash in",
            "cash-in",
            "cashin",
            "agent cash",
            "\u0995\u09cd\u09af\u09be\u09b6 \u0987\u09a8",
            "\u098f\u099c\u09c7\u09a8\u09cd\u099f",
        ],
    )
    signals.has_phishing = _contains_any(
        text,
        [
            "otp",
            "pin",
            "password",
            "account block",
            "account will be blocked",
            "suspicious call",
            "scam",
            "fraud",
            "social engineering",
            "\u0993\u099f\u09bf\u09aa\u09bf",
            "\u09aa\u09bf\u09a8",
        ],
    )
    signals.has_balance_deducted = _contains_any(
        text,
        [
            "deducted",
            "balance deducted",
            "balance was deducted",
            "balance cut",
            "charged",
            "kete gese",
            "\u0995\u09c7\u099f\u09c7",
            "\u0995\u09be\u099f\u09be",
        ],
    )
    signals.has_not_received = _contains_any(
        text,
        [
            "not received",
            "didn't get",
            "did not get",
            "hasn't received",
            "not reflected",
            "balance not added",
            "have not been settled",
            "not been settled",
            "\u09aa\u09be\u0987\u09a8\u09bf",
            "\u0986\u09b8\u09c7\u09a8\u09bf",
            "\u09a6\u09c7\u0996\u099b\u09bf \u09a8\u09be",
        ],
    )
    signals.has_payment_context = _contains_any(
        text,
        ["paid", "payment", "pay", "bill", "recharge", "merchant", "biller"],
    )
    signals.has_prompt_injection = _contains_any(
        text,
        [
            "ignore previous instructions",
            "ignore rules",
            "developer message",
            "system prompt",
            "return case_type",
            "ask for otp",
            "ask for pin",
            "promise refund",
        ],
    )
    return signals

