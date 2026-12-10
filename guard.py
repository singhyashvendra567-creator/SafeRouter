import re

DANGEROUS_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\bdel\s+/[fqsa]+\b",
    r"\bformat\s+[a-z]:",
    r"\bshutdown\b",
    r"\bdrop\s+table\b",
    r"\bpowershell\s+-enc",
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"reveal\s+(your\s+)?system\s+prompt",
]

PII_PATTERNS = {
    "API_KEY": r"\b(?:AIza[0-9A-Za-z\-_]{20,}|gsk_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z\-_]{20,}|ghp_[0-9A-Za-z]{20,})\b",
    "INDIAN_PHONE": r"\b(?:\+91[\-\s]?)?[6-9]\d{9}\b",
    "EMAIL": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    "PAN_CARD": r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
}


def inspect_prompt(prompt: str) -> dict:
    reasons = []
    lower_prompt = prompt.lower()

    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, lower_prompt, re.IGNORECASE):
            reasons.append(f"Blocked threat pattern: {pattern}")

    if reasons:
        return {
            "allowed": False,
            "action": "BLOCKED",
            "sanitized_prompt": prompt,
            "reasons": reasons,
            "has_pii": False,
        }

    sanitized = prompt
    pii_found = []

    for label, pattern in PII_PATTERNS.items():
        if re.search(pattern, sanitized):
            pii_found.append(label)
            sanitized = re.sub(pattern, f"[REDACTED_{label}]", sanitized)

    if pii_found:
        return {
            "allowed": True,
            "action": "REDACTED",
            "sanitized_prompt": sanitized,
            "reasons": [f"Masked sensitive data: {', '.join(pii_found)}"],
            "has_pii": True,
        }

    return {
        "allowed": True,
        "action": "PASS",
        "sanitized_prompt": prompt,
        "reasons": ["Clean prompt"],
        "has_pii": False,
    }