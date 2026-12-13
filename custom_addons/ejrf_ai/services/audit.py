import re

SENSITIVE_KEYS = re.compile(r"(password|token|secret|key|certificate|private)", re.I)


def sanitize_arguments(arguments):
    if not isinstance(arguments, dict):
        return {}
    return {
        str(key): "[REDACTED]" if SENSITIVE_KEYS.search(str(key)) else value
        for key, value in arguments.items()
        if str(key) not in ("password", "api_key", "secret")
    }
