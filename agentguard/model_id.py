import re

DEFAULT = "gemini-3.5-flash-lite"

def normalize(value):
    value = (value or "").strip()
    while re.match(r"(?i)^GEMINI_MODEL\s*=", value):
        value = value.split("=", 1)[1].strip()
    value = value.removeprefix("models/")
    if not value or value == "gemini-2.5-flash":
        return DEFAULT
    if not re.fullmatch(r"gemini-[a-z0-9][a-z0-9._-]*", value):
        raise ValueError("Invalid GEMINI_MODEL. Run SETUP.bat or enter a plain Gemini model ID.")
    return value
