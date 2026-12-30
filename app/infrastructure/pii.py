import re

CPF_PATTERN = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_PATTERN = re.compile(r"\(\d{2}\)\s?\d{4,5}-\d{4}")


def mask_pii(text: str) -> str:
    text = CPF_PATTERN.sub("[CPF-REDACTED]", text)
    text = EMAIL_PATTERN.sub("[EMAIL-REDACTED]", text)
    text = PHONE_PATTERN.sub("[PHONE-REDACTED]", text)
    return text