from __future__ import annotations

import re


BANGLA_DIGITS = str.maketrans(
    {
        "\u09e6": "0",
        "\u09e7": "1",
        "\u09e8": "2",
        "\u09e9": "3",
        "\u09ea": "4",
        "\u09eb": "5",
        "\u09ec": "6",
        "\u09ed": "7",
        "\u09ee": "8",
        "\u09ef": "9",
    }
)

MONEY_WORDS = r"(?:taka|tk|bdt|\u099f\u09be\u0995\u09be)"
PHONE_RE = re.compile(r"(?<!\d)(?:\+?88)?01[3-9]\d{8}(?!\d)")
COUNTERPARTY_RE = re.compile(r"\b(?:MERCHANT|AGENT|BILLER)-[A-Z0-9-]+\b", re.IGNORECASE)
TXN_RE = re.compile(r"\bTXN-[A-Z0-9-]+\b", re.IGNORECASE)


def convert_bangla_digits(text: str) -> str:
    return text.translate(BANGLA_DIGITS)


def normalize_text(text: str) -> str:
    cleaned = convert_bangla_digits(text or "")
    cleaned = cleaned.replace("\u2019", "'").replace("\u2018", "'")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2013", "-").replace("\u2014", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned.casefold()


def detect_language(text: str, requested: str | None = None) -> str:
    if requested in {"en", "bn", "mixed"}:
        return requested
    has_bangla = any("\u0980" <= ch <= "\u09ff" for ch in text)
    has_ascii_words = bool(re.search(r"[a-zA-Z]{2,}", text))
    if has_bangla and has_ascii_words:
        return "mixed"
    if has_bangla:
        return "bn"
    return "en"


def normalize_phone(raw: str) -> str | None:
    digits = re.sub(r"\D", "", convert_bangla_digits(raw or ""))
    if digits.startswith("8801") and len(digits) == 13:
        return f"+{digits}"
    if digits.startswith("01") and len(digits) == 11:
        return f"+88{digits}"
    return None


def extract_phones(text: str) -> list[str]:
    seen: set[str] = set()
    phones: list[str] = []
    normalized = convert_bangla_digits(text)
    for match in PHONE_RE.finditer(normalized):
        phone = normalize_phone(match.group(0))
        if phone and phone not in seen:
            phones.append(phone)
            seen.add(phone)
    return phones


def extract_counterparties(text: str) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for match in COUNTERPARTY_RE.finditer(convert_bangla_digits(text or "")):
        value = match.group(0).upper()
        if value not in seen:
            result.append(value)
            seen.add(value)
    return result


def normalize_counterparty(value: str | None) -> str | None:
    if not value:
        return None
    phone = normalize_phone(value)
    if phone:
        return phone
    return re.sub(r"\s+", "", convert_bangla_digits(str(value))).upper()


def extract_transaction_ids(text: str) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for match in TXN_RE.finditer(text or ""):
        value = match.group(0).upper()
        if value not in seen:
            result.append(value)
            seen.add(value)
    return result


def _overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    return any(span[0] < other[1] and other[0] < span[1] for other in spans)


def extract_amounts(text: str) -> list[float]:
    normalized = normalize_text(text)
    phone_spans = [m.span() for m in PHONE_RE.finditer(normalized)]
    txn_spans = [m.span() for m in TXN_RE.finditer(normalized)]
    skip_spans = phone_spans + txn_spans
    seen: set[float] = set()
    amounts: list[float] = []

    patterns = [
        re.compile(rf"(?<![\w+-])(\d{{1,9}}(?:\.\d+)?)\s*{MONEY_WORDS}\b", re.IGNORECASE),
        re.compile(rf"\b{MONEY_WORDS}\s*(\d{{1,9}}(?:\.\d+)?)\b", re.IGNORECASE),
    ]
    for pattern in patterns:
        for match in pattern.finditer(normalized):
            if _overlaps(match.span(1), skip_spans):
                continue
            value = float(match.group(1))
            if value not in seen:
                amounts.append(value)
                seen.add(value)

    money_context = bool(
        re.search(
            rf"{MONEY_WORDS}|sent|paid|pay|transfer|deduct|charged|refund|reverse|"
            rf"\u09aa\u09be\u09a0|\u0995\u09c7\u099f\u09c7|\u099f\u09be\u0995\u09be|\u09ab\u09c7\u09b0\u09a4",
            normalized,
            re.IGNORECASE,
        )
    )
    if money_context:
        for match in re.finditer(r"(?<![\w+-])(\d{1,9}(?:\.\d+)?)(?![\w-])", normalized):
            if _overlaps(match.span(1), skip_spans):
                continue
            if re.match(r"\s*(?:am|pm)\b", normalized[match.end() :]):
                continue
            value = float(match.group(1))
            if len(match.group(1).split(".")[0]) >= 10:
                continue
            if value not in seen:
                amounts.append(value)
                seen.add(value)
    return amounts


def primary_amount(text: str) -> float | None:
    amounts = extract_amounts(text)
    return amounts[0] if amounts else None

