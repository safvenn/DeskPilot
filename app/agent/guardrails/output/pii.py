import re


def redact_pii(text: str) -> str:

    patterns = {
        
        "EMAIL": r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b",

        "AADHAAR": r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b",

        "PHONE": r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)",

        "PAN": r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"
    }

    for label, pattern in patterns.items():
        text = re.sub(pattern, f"[REDACTED_{label}]", text)

    return text