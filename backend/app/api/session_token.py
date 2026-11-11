"""Session-bound tokens for preference writes."""

import hashlib
import hmac

from fastapi import Request

from app.api.deps import SESSION_COOKIE


def session_write_token(request: Request, domain: bytes) -> str:
    """Bind a write token to the verified session and its preference domain."""
    cookie = request.cookies[SESSION_COOKIE]
    key = request.app.state.settings.secrets_key.get_secret_value().encode("utf-8")
    return hmac.new(key, domain + b"\0" + cookie.encode("utf-8"), hashlib.sha256).hexdigest()
