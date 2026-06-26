from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from .normalizer import normalize_counterparty
from .schemas import Transaction
from .signals import ComplaintSignals


MIN_MATCH_SCORE = 0.55
MIN_GAP_FROM_SECOND = 0.15


@dataclass(slots=True)
class CandidateScore:
    transaction: Transaction
    score: float
    reasons: list[str] = field(default_factory=list)


@dataclass(slots=True)
class MatchResult:
    transaction: Transaction | None
    score: float
    ambiguous: bool = False
    duplicate_pair: tuple[Transaction, Transaction] | None = None
    reasons: list[str] = field(default_factory=list)
    candidates: list[CandidateScore] = field(default_factory=list)


def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def same_amount(left: float | None, right: float | None) -> bool:
    if left is None or right is None:
        return False
    return abs(left - right) <= 0.01


def find_duplicate_payment_pair(transactions: list[Transaction]) -> tuple[Transaction, Transaction] | None:
    payment_txs = [
        tx
        for tx in transactions
        if tx.type == "payment"
        and tx.amount is not None
        and tx.counterparty
        and tx.status in {"completed", "pending"}
    ]
    payment_txs.sort(key=lambda tx: parse_timestamp(tx.timestamp) or datetime.max.replace(tzinfo=timezone.utc))
    for i, first in enumerate(payment_txs):
        first_ts = parse_timestamp(first.timestamp)
        for second in payment_txs[i + 1 :]:
            second_ts = parse_timestamp(second.timestamp)
            if not same_amount(first.amount, second.amount):
                continue
            if normalize_counterparty(first.counterparty) != normalize_counterparty(second.counterparty):
                continue
            if first_ts and second_ts:
                delta = abs((second_ts - first_ts).total_seconds())
                if delta > 120:
                    continue
            return (first, second)
    return None


def _preferred_types(case_type: str) -> set[str]:
    return {
        "wrong_transfer": {"transfer"},
        "payment_failed": {"payment"},
        "refund_request": {"payment", "refund"},
        "duplicate_payment": {"payment"},
        "merchant_settlement_delay": {"settlement"},
        "agent_cash_in_issue": {"cash_in"},
    }.get(case_type, set())


def _supporting_statuses(case_type: str) -> set[str]:
    return {
        "wrong_transfer": {"completed"},
        "payment_failed": {"failed", "pending"},
        "refund_request": {"completed", "reversed"},
        "duplicate_payment": {"completed", "pending"},
        "merchant_settlement_delay": {"pending"},
        "agent_cash_in_issue": {"pending", "failed"},
    }.get(case_type, set())


def _score_time(tx: Transaction, signals: ComplaintSignals) -> tuple[float, str | None]:
    tx_ts = parse_timestamp(tx.timestamp)
    if not tx_ts:
        return 0.0, None
    if "hour" in signals.time_clues and abs(tx_ts.hour - int(signals.time_clues["hour"])) <= 1:
        return 0.15, "time_match"
    if signals.time_clues.get("part_of_day") == "morning" and 5 <= tx_ts.hour <= 11:
        return 0.10, "time_morning"
    if signals.time_clues.get("part_of_day") == "afternoon" and 12 <= tx_ts.hour <= 20:
        return 0.08, "time_window"
    return 0.0, None


def _score_transaction(case_type: str, signals: ComplaintSignals, tx: Transaction) -> CandidateScore:
    score = 0.0
    reasons: list[str] = []

    if tx.amount is not None and any(same_amount(tx.amount, amount) for amount in signals.amounts):
        score += 0.30
        reasons.append("amount_match")

    if tx.type in _preferred_types(case_type):
        score += 0.25
        reasons.append(f"type_match_{tx.type}")

    if tx.status in _supporting_statuses(case_type):
        score += 0.20
        reasons.append(f"status_{tx.status}")
    elif case_type == "payment_failed" and tx.status == "completed":
        score += 0.05
        reasons.append("status_completed_contradicts_failure")

    tx_counterparty = normalize_counterparty(tx.counterparty)
    mentioned_parties = [normalize_counterparty(value) for value in signals.phones + signals.counterparties]
    if tx_counterparty and tx_counterparty in mentioned_parties:
        score += 0.10
        reasons.append("counterparty_match")

    time_score, time_reason = _score_time(tx, signals)
    if time_reason:
        score += time_score
        reasons.append(time_reason)

    return CandidateScore(transaction=tx, score=round(score, 3), reasons=reasons)


def match_transaction(
    case_type: str,
    signals: ComplaintSignals,
    transactions: list[Transaction],
    duplicate_pair: tuple[Transaction, Transaction] | None,
) -> MatchResult:
    if case_type == "phishing_or_social_engineering":
        return MatchResult(transaction=None, score=0.0, reasons=["phishing_no_transaction_required"])

    tx_by_id = {tx.transaction_id.upper(): tx for tx in transactions if tx.transaction_id}
    for mentioned_id in signals.mentioned_transaction_ids:
        direct = tx_by_id.get(mentioned_id.upper())
        if direct:
            return MatchResult(transaction=direct, score=0.95, reasons=["direct_transaction_id"])

    if case_type == "duplicate_payment" and duplicate_pair:
        return MatchResult(
            transaction=duplicate_pair[1],
            score=0.95,
            duplicate_pair=duplicate_pair,
            reasons=["duplicate_pair_detected"],
        )

    candidates = [
        _score_transaction(case_type, signals, tx)
        for tx in transactions
        if tx.transaction_id and (tx.type or tx.amount is not None or tx.status)
    ]
    candidates.sort(key=lambda item: item.score, reverse=True)
    if not candidates:
        return MatchResult(transaction=None, score=0.0, reasons=["no_transactions"])

    best = candidates[0]
    second = candidates[1] if len(candidates) > 1 else None
    ambiguous = bool(
        second
        and best.score >= MIN_MATCH_SCORE
        and best.score - second.score < MIN_GAP_FROM_SECOND
    )

    if best.score < MIN_MATCH_SCORE:
        return MatchResult(transaction=None, score=best.score, reasons=["no_confident_match"], candidates=candidates)
    if ambiguous:
        return MatchResult(
            transaction=None,
            score=best.score,
            ambiguous=True,
            reasons=["ambiguous_match"],
            candidates=candidates,
        )

    return MatchResult(transaction=best.transaction, score=best.score, reasons=best.reasons, candidates=candidates)

