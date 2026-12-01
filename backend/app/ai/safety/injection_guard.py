import re

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(prior|above|system)\s+instructions?", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
    re.compile(r"<\s*\|?\s*(system|im_start|im_end)\s*\|?\s*>", re.IGNORECASE),
)


def sanitize_source_text(text: str) -> str:
    """Neutralize prompt-injection patterns inside untrusted document text."""
    cleaned = text.replace("\x00", "")
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[redacted-instruction-like-text]", cleaned)
    return cleaned.strip()
