"""Hide log lines that can contain credentials."""

from __future__ import annotations

_MASK = "[redacted]"
_MARKERS = (
    "authorization",
    "bearer ",
    "cookie",
    "dhak_",
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "api-key",
    "apikey",
    "access_key",
    "accesskey",
    "x-amz-signature",
    "credential",
)


def mask_secrets(text: str, session_cookie: str | None = None) -> str:
    """Replace each line that can contain a credential. This cannot find every secret."""
    result: list[str] = []
    quoted = private_key = False
    for line in text.split("\n"):
        lower = line.lower()
        trace = line.lstrip().startswith("+") or " + " in line or " ++" in line
        private_key = private_key or ("-----begin " in lower and "private key-----" in lower)
        sensitive = bool(session_cookie and session_cookie in line) or any(
            marker in lower for marker in _MARKERS
        )
        if not (trace or quoted or private_key or sensitive):
            result.append(line)
            continue
        # A quoted shell value can continue on the next lines.
        if (trace or quoted or sensitive) and line.count("'") % 2:
            quoted = not quoted
        if "-----end " in lower and "private key-----" in lower:
            private_key = False
        result.append(_MASK if line else line)
    return "\n".join(result)
