from __future__ import annotations

from .classifier import classify_case, determine_severity, requires_human_review, route_department
from .matcher import find_duplicate_payment_pair, match_transaction
from .response_builder import build_response
from .safety import sanitize_response
from .schemas import AnalyzeTicketRequest, AnalyzeTicketResponse
from .signals import extract_signals
from .verdict import decide_verdict


def analyze_ticket(req: AnalyzeTicketRequest) -> AnalyzeTicketResponse:
    signals = extract_signals(req.complaint, req.language)
    duplicate_pair = find_duplicate_payment_pair(req.transaction_history)
    case_type = classify_case(req, signals, duplicate_pair)
    match = match_transaction(case_type, signals, req.transaction_history, duplicate_pair)
    verdict = decide_verdict(case_type, match, req.transaction_history, signals)
    department = route_department(case_type, verdict, req)
    severity = determine_severity(case_type, verdict, signals, match.transaction)
    human_review = requires_human_review(case_type, verdict, severity, signals, match)
    response = build_response(
        req=req,
        case_type=case_type,
        verdict=verdict,
        department=department,
        severity=severity,
        match=match,
        signals=signals,
        human_review_required=human_review,
    )
    return sanitize_response(response)

