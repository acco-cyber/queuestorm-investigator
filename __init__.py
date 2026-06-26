from __future__ import annotations

from .matcher import MatchResult, same_amount
from .normalizer import normalize_counterparty
from .schemas import Transaction
from .signals import ComplaintSignals


def established_recipient_pattern(selected: Transaction | None, transactions: list[Transaction]) -> bool:
    if not selected or selected.type != "transfer" or not selected.counterparty:
        return False
    selected_party = normalize_counterparty(selected.counterparty)
    selected_id = selected.transaction_id
    prior_count = 0
    for tx in transactions:
        if tx.transaction_id == selected_id:
            continue
        if tx.type != "transfer" or tx.status != "completed":
            continue
        if normalize_counterparty(tx.counterparty) == selected_party:
            prior_count += 1
    return prior_count >= 2


def _matching_payment_count(transactions: list[Transaction], signals: ComplaintSignals) -> int:
    count = 0
    for tx in transactions:
        if tx.type != "payment" or tx.amount is None:
            continue
        if not signals.amounts or any(same_amount(tx.amount, amount) for amount in signals.amounts):
            count += 1
    return count


def decide_verdict(
    case_type: str,
    match: MatchResult,
    transactions: list[Transaction],
    signals: ComplaintSignals,
) -> str:
    selected = match.transaction
    if match.ambiguous:
        return "insufficient_data"

    if case_type == "phishing_or_social_engineering":
        return "insufficient_data"

    if case_type == "wrong_transfer":
        if not selected:
            return "insufficient_data"
        if established_recipient_pattern(selected, transactions):
            return "inconsistent"
        return "consistent" if selected.status == "completed" else "insufficient_data"

    if case_type == "payment_failed":
        if not selected:
            return "insufficient_data"
        if selected.status in {"failed", "pending"}:
            return "consistent"
        if selected.status == "completed" and signals.has_failed_payment:
            return "inconsistent"
        return "insufficient_data"

    if case_type == "refund_request":
        if not selected:
            return "insufficient_data"
        if selected.type in {"payment", "refund"} and selected.status == "completed":
            return "consistent"
        if selected.status == "reversed":
            return "inconsistent"
        return "insufficient_data"

    if case_type == "duplicate_payment":
        if match.duplicate_pair:
            return "consistent"
        if _matching_payment_count(transactions, signals) <= 1:
            return "inconsistent"
        return "insufficient_data"

    if case_type == "merchant_settlement_delay":
        if not selected:
            return "insufficient_data"
        if selected.type == "settlement" and selected.status == "pending":
            return "consistent"
        if selected.type == "settlement" and selected.status in {"completed", "reversed"}:
            return "inconsistent"
        return "insufficient_data"

    if case_type == "agent_cash_in_issue":
        if not selected:
            return "insufficient_data"
        if selected.type == "cash_in" and selected.status in {"pending", "failed"}:
            return "consistent"
        if selected.type == "cash_in" and selected.status == "completed" and signals.has_not_received:
            return "inconsistent"
        return "insufficient_data"

    return "insufficient_data"

