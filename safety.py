from __future__ import annotations

from .matcher import MatchResult
from .normalizer import normalize_counterparty
from .schemas import AnalyzeTicketRequest, AnalyzeTicketResponse, Transaction
from .signals import ComplaintSignals


def amount_label(signals: ComplaintSignals, tx: Transaction | None) -> str:
    amount = signals.primary_amount if signals.primary_amount is not None else (tx.amount if tx else None)
    if amount is None:
        return "the reported amount"
    if float(amount).is_integer():
        return f"{int(amount)} BDT"
    return f"{amount:.2f} BDT"


def tx_id(tx: Transaction | None) -> str:
    return tx.transaction_id if tx and tx.transaction_id else "the relevant transaction"


def _counterparty(tx: Transaction | None) -> str:
    if not tx or not tx.counterparty:
        return "the counterparty"
    return normalize_counterparty(tx.counterparty) or tx.counterparty


def _ambiguous_summary(req: AnalyzeTicketRequest, signals: ComplaintSignals, match: MatchResult) -> str:
    amount = amount_label(signals, None)
    count = len([candidate for candidate in match.candidates if candidate.score >= 0.55])
    if count:
        return (
            f"Customer reports an issue involving {amount}, but {count} transactions in the history are plausible matches. "
            "Insufficient detail to identify the exact transaction safely."
        )
    return "Customer reports a financial issue, but no transaction in the supplied history can be matched confidently."


def build_agent_summary(
    req: AnalyzeTicketRequest,
    case_type: str,
    verdict: str,
    signals: ComplaintSignals,
    match: MatchResult,
) -> str:
    selected = match.transaction
    amount = amount_label(signals, selected)
    if match.ambiguous:
        return _ambiguous_summary(req, signals, match)
    if case_type == "wrong_transfer" and selected:
        if verdict == "inconsistent":
            return (
                f"Customer claims {tx_id(selected)} ({amount} to {_counterparty(selected)}) was a wrong transfer, "
                "but prior completed transfers to the same counterparty suggest an established recipient."
            )
        return f"Customer reports sending {amount} via {tx_id(selected)} to {_counterparty(selected)}, which they believe was the wrong recipient."
    if case_type == "payment_failed" and selected:
        return f"Customer reports {tx_id(selected)} for {amount} failed while balance may have been deducted. Transaction status is {selected.status or 'unknown'}."
    if case_type == "refund_request" and selected:
        return f"Customer requests refund review for {tx_id(selected)}, a {amount} merchant payment. Evidence verdict: {verdict}."
    if case_type == "duplicate_payment" and match.duplicate_pair:
        first, second = match.duplicate_pair
        return (
            f"Customer reports a duplicate payment. Two identical {amount} payments to {_counterparty(second)} "
            f"appear close together ({tx_id(first)} and {tx_id(second)}). The second is likely the duplicate."
        )
    if case_type == "merchant_settlement_delay" and selected:
        return f"Merchant reports delayed settlement of {amount}. {tx_id(selected)} is currently {selected.status or 'unknown'}."
    if case_type == "agent_cash_in_issue" and selected:
        return f"Customer reports {amount} cash-in via {_counterparty(selected)} ({tx_id(selected)}) not reflected in balance. Transaction status is {selected.status or 'unknown'}."
    if case_type == "phishing_or_social_engineering":
        return "Customer reports a suspicious contact asking for sensitive credentials or threatening account action. Treat as likely social engineering."
    return "Customer reports a vague financial concern without enough detail to identify a relevant transaction."


def build_next_action(case_type: str, verdict: str, match: MatchResult) -> str:
    selected = match.transaction
    identifier = tx_id(selected)
    if match.ambiguous:
        return "Ask for the missing counterparty, transaction ID, amount, and approximate time before opening any dispute workflow."
    templates = {
        "wrong_transfer": f"Verify {identifier} details with the customer and initiate the wrong-transfer dispute workflow per policy.",
        "payment_failed": f"Investigate {identifier} ledger status. If balance was deducted on a failed payment, start the standard reversal flow within SLA.",
        "refund_request": "Inform the customer that refund eligibility depends on merchant or policy review. Do not promise a refund.",
        "duplicate_payment": "Verify the duplicate with payments_ops or the biller before initiating any eligible reversal process.",
        "merchant_settlement_delay": "Route to merchant_operations to verify settlement batch status and communicate an updated ETA.",
        "agent_cash_in_issue": f"Investigate {identifier} with agent_operations and confirm settlement state.",
        "phishing_or_social_engineering": "Escalate to fraud_risk immediately and remind the customer that the company never asks for PIN, OTP, or password.",
        "other": "Ask for transaction ID, amount, approximate time, and a short description of what went wrong.",
    }
    if verdict == "inconsistent" and case_type == "wrong_transfer":
        return "Flag for human review and verify whether this was genuinely a wrong transfer given the established recipient pattern."
    return templates[case_type]


def build_customer_reply(req: AnalyzeTicketRequest, case_type: str, match: MatchResult) -> str:
    selected = match.transaction
    identifier = tx_id(selected)
    if match.ambiguous:
        return (
            "Thank you for reaching out. We see multiple possible matching transactions. "
            "Please share the counterparty number or transaction ID so we can identify the right one. "
            "Please do not share your PIN or OTP with anyone."
        )
    if case_type == "wrong_transfer":
        return (
            f"We have noted your concern about transaction {identifier}. Please do not share your PIN or OTP with anyone. "
            "Our dispute team will review the case and contact you through official support channels."
        )
    if case_type == "payment_failed":
        return (
            f"We have noted that transaction {identifier} may have caused an unexpected balance deduction. "
            "Our payments team will review the case and any eligible amount will be returned through official channels. "
            "Please do not share your PIN or OTP with anyone."
        )
    if case_type == "refund_request":
        return (
            "Thank you for reaching out. Refund eligibility for completed merchant payments depends on merchant policy "
            "or applicable rules. We will guide you through the official process. Please do not share your PIN or OTP with anyone."
        )
    if case_type == "duplicate_payment":
        return (
            f"We have noted the possible duplicate payment for transaction {identifier}. Our payments team will verify it "
            "and any eligible amount will be returned through official channels. Please do not share your PIN or OTP with anyone."
        )
    if case_type == "merchant_settlement_delay":
        return (
            f"We have noted your concern about settlement {identifier}. Our merchant operations team will check the batch status "
            "and update you on the expected settlement time through official channels."
        )
    if case_type == "agent_cash_in_issue":
        if req.language == "bn":
            return (
                f"\u0986\u09aa\u09a8\u09be\u09b0 \u09b2\u09c7\u09a8\u09a6\u09c7\u09a8 {identifier} \u098f\u09b0 \u09ac\u09bf\u09b7\u09af\u09bc\u09c7 "
                "\u0986\u09ae\u09b0\u09be \u0985\u09ac\u0997\u09a4 \u09b9\u09af\u09bc\u09c7\u099b\u09bf\u0964 "
                "\u0986\u09ae\u09be\u09a6\u09c7\u09b0 \u098f\u099c\u09c7\u09a8\u09cd\u099f \u0985\u09aa\u09be\u09b0\u09c7\u09b6\u09a8\u09cd\u09b8 \u09a6\u09b2 "
                "\u098f\u099f\u09bf \u09a6\u09cd\u09b0\u09c1\u09a4 \u09af\u09be\u099a\u09be\u0987 \u0995\u09b0\u09ac\u09c7 \u098f\u09ac\u0982 "
                "\u0985\u09ab\u09bf\u09b8\u09bf\u09af\u09bc\u09be\u09b2 \u099a\u09cd\u09af\u09be\u09a8\u09c7\u09b2\u09c7 \u0986\u09aa\u09a8\u09be\u0995\u09c7 "
                "\u099c\u09be\u09a8\u09be\u09ac\u09c7\u0964 \u0985\u09a8\u09c1\u0997\u09cd\u09b0\u09b9 \u0995\u09b0\u09c7 \u0995\u09be\u09b0\u09cb "
                "\u09b8\u09be\u09a5\u09c7 \u0986\u09aa\u09a8\u09be\u09b0 \u09aa\u09bf\u09a8 \u09ac\u09be \u0993\u099f\u09bf\u09aa\u09bf "
                "\u09b6\u09c7\u09af\u09bc\u09be\u09b0 \u0995\u09b0\u09ac\u09c7\u09a8 \u09a8\u09be\u0964"
            )
        return (
            f"We have noted your concern about transaction {identifier}. Our agent operations team will verify it through "
            "official channels. Please do not share your PIN or OTP with anyone."
        )
    if case_type == "phishing_or_social_engineering":
        return (
            "Thank you for reaching out before sharing any information. We never ask for your PIN, OTP, or password under any "
            "circumstances. Please do not share these with anyone, even if they claim to be from us. Our fraud team has been notified."
        )
    return (
        "Thank you for reaching out. To help you faster, please share the transaction ID, the amount involved, and a short "
        "description of what went wrong. Please do not share your PIN or OTP with anyone."
    )


def build_reason_codes(
    case_type: str,
    verdict: str,
    department: str,
    signals: ComplaintSignals,
    match: MatchResult,
) -> list[str]:
    codes: list[str] = [case_type]
    if match.transaction:
        codes.append("transaction_match")
    if match.ambiguous:
        codes.append("ambiguous_match")
    if match.duplicate_pair:
        codes.append("duplicate_pair_detected")
    if verdict == "inconsistent":
        codes.append("evidence_inconsistent")
    if verdict == "insufficient_data":
        codes.append("needs_clarification")
    if signals.has_prompt_injection:
        codes.append("prompt_injection_ignored")
    if signals.has_balance_deducted:
        codes.append("potential_balance_deduction")
    if signals.has_phishing:
        codes.append("credential_protection")
    codes.append(department)

    deduped: list[str] = []
    for code in codes:
        safe = code.lower().replace("-", "_")
        if safe not in deduped:
            deduped.append(safe)
    return deduped


def calculate_confidence(case_type: str, verdict: str, match: MatchResult) -> float:
    if case_type == "phishing_or_social_engineering":
        return 0.95
    if match.duplicate_pair:
        return 0.93
    if "direct_transaction_id" in match.reasons:
        return 0.90
    if match.ambiguous:
        return 0.65
    if verdict == "inconsistent":
        return 0.75
    if match.transaction and verdict == "consistent":
        return round(min(0.94, 0.52 + match.score * 0.45), 2)
    if verdict == "insufficient_data":
        return 0.60
    return 0.70


def build_response(
    req: AnalyzeTicketRequest,
    case_type: str,
    verdict: str,
    department: str,
    severity: str,
    match: MatchResult,
    signals: ComplaintSignals,
    human_review_required: bool,
) -> AnalyzeTicketResponse:
    return AnalyzeTicketResponse(
        ticket_id=req.ticket_id,
        relevant_transaction_id=match.transaction.transaction_id if match.transaction else None,
        evidence_verdict=verdict,  # type: ignore[arg-type]
        case_type=case_type,  # type: ignore[arg-type]
        severity=severity,  # type: ignore[arg-type]
        department=department,  # type: ignore[arg-type]
        agent_summary=build_agent_summary(req, case_type, verdict, signals, match),
        recommended_next_action=build_next_action(case_type, verdict, match),
        customer_reply=build_customer_reply(req, case_type, match),
        human_review_required=human_review_required,
        confidence=calculate_confidence(case_type, verdict, match),
        reason_codes=build_reason_codes(case_type, verdict, department, signals, match),
    )

