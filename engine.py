from __future__ import annotations

from .matcher import MatchResult
from .schemas import AnalyzeTicketRequest, Transaction
from .signals import ComplaintSignals


def classify_case(
    req: AnalyzeTicketRequest,
    signals: ComplaintSignals,
    duplicate_pair: tuple[Transaction, Transaction] | None,
) -> str:
    has_payment_tx = any(tx.type == "payment" for tx in req.transaction_history)
    has_transfer_tx = any(tx.type == "transfer" for tx in req.transaction_history)
    has_cash_in_tx = any(tx.type == "cash_in" for tx in req.transaction_history)

    if signals.has_phishing:
        return "phishing_or_social_engineering"
    if duplicate_pair or signals.has_duplicate_payment:
        return "duplicate_payment"
    if signals.has_agent_cash_in or req.user_type == "agent" or (req.channel == "field_agent" and has_cash_in_tx):
        return "agent_cash_in_issue"
    if signals.has_merchant_settlement or req.user_type == "merchant" or req.channel == "merchant_portal":
        return "merchant_settlement_delay"
    if signals.has_failed_payment or (signals.has_balance_deducted and has_payment_tx):
        return "payment_failed"
    if signals.has_wrong_transfer or (signals.has_not_received and has_transfer_tx):
        return "wrong_transfer"
    if signals.has_refund_request:
        return "refund_request"
    return "other"


def route_department(case_type: str, verdict: str, req: AnalyzeTicketRequest) -> str:
    if case_type == "phishing_or_social_engineering":
        return "fraud_risk"
    if case_type == "wrong_transfer":
        return "dispute_resolution"
    if case_type in {"payment_failed", "duplicate_payment"}:
        return "payments_ops"
    if case_type == "merchant_settlement_delay":
        return "merchant_operations"
    if case_type == "agent_cash_in_issue":
        return "agent_operations"
    if case_type == "refund_request" and verdict == "inconsistent":
        return "dispute_resolution"
    return "customer_support"


def _case_amount(signals: ComplaintSignals, tx: Transaction | None) -> float | None:
    if signals.primary_amount is not None:
        return signals.primary_amount
    return tx.amount if tx and tx.amount is not None else None


def determine_severity(case_type: str, verdict: str, signals: ComplaintSignals, tx: Transaction | None) -> str:
    amount = _case_amount(signals, tx) or 0.0
    if case_type == "phishing_or_social_engineering":
        return "critical"
    if amount >= 100000:
        return "critical"
    if verdict == "inconsistent":
        return "medium"
    if case_type in {"wrong_transfer", "payment_failed", "duplicate_payment", "agent_cash_in_issue"}:
        if verdict == "insufficient_data":
            return "medium" if case_type == "wrong_transfer" else "low"
        return "high" if amount >= 1000 or case_type in {"wrong_transfer", "duplicate_payment"} else "medium"
    if case_type == "merchant_settlement_delay":
        return "medium"
    if case_type == "refund_request":
        return "medium" if amount >= 10000 else "low"
    return "low"


def requires_human_review(
    case_type: str,
    verdict: str,
    severity: str,
    signals: ComplaintSignals,
    match: MatchResult,
) -> bool:
    if case_type == "phishing_or_social_engineering":
        return True
    if signals.has_prompt_injection:
        return True
    if severity == "critical":
        return True
    if verdict == "inconsistent":
        return True
    if match.ambiguous and match.transaction is None:
        return False
    if case_type in {"wrong_transfer", "duplicate_payment", "agent_cash_in_issue"} and match.transaction:
        return True
    return False

