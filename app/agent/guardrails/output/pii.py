import re


def _last_digits(value: str, count: int = 4) -> str:
    return re.sub(r"\D", "", value)[-count:]


def redact_pii(text: str) -> str:

    patterns = {
        
        "EMAIL": r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b",

        "AADHAAR": r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b",

        "PHONE": r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)",

        "PAN": r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"
    }

    email_pattern = patterns.pop("EMAIL")
    text = re.sub(
        email_pattern,
        lambda match: f"{match.group(0).split('@', 1)[0][:2]}****@{match.group(0).split('@', 1)[1]}",
        text,
    )

    text = re.sub(
        patterns["AADHAAR"],
        lambda match: f"XXXX XXXX {_last_digits(match.group(0))}",
        text,
    )
    text = re.sub(
        patterns["PHONE"],
        lambda match: f"******{_last_digits(match.group(0))}",
        text,
    )
    text = re.sub(
        patterns["PAN"],
        lambda match: f"{match.group(0)[:2]}******{match.group(0)[-2:]}",
        text,
        flags=re.IGNORECASE,
    )

    # Suppress labelled identity fields even if a model reformats a profile.
    return re.sub(
        r"(?i)(\b(?:full[ _]name|employee[ _](?:code|id)|joining[ _]date|date of birth)"
        r"\b[*\s]*[:=][*\s]*)[^,;\n]+(?:,\s*\d{4}\b)?",
        r"\1[redacted]", text,
    )
