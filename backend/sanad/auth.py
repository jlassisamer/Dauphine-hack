"""Password verification and signed bearer sessions for the controlled pilot."""
from __future__ import annotations
import base64, hashlib, hmac, json, secrets, time
from typing import Callable
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .config import settings

security = HTTPBearer(auto_error=False)

def hash_password(password: str, salt: bytes | None = None) -> str:
    if len(password) < 12: raise ValueError("Passwords must contain at least 12 characters.")
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return "pbkdf2_sha256$600000$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(derived).decode()

def verify_password(password: str, encoded: str) -> bool:
    try:
        _, rounds, salt_b64, digest_b64 = encoded.split("$")
        salt = base64.urlsafe_b64decode(salt_b64); expected = base64.urlsafe_b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, int(rounds))
        return hmac.compare_digest(actual, expected)
    except Exception: return False

def _b64(value: bytes) -> str: return base64.urlsafe_b64encode(value).rstrip(b"=").decode()
def _unb64(value: str) -> bytes: return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def issue_token(user: dict) -> str:
    payload = {"sub": user["user_id"], "role": user["role"], "exp": int(time.time()) + settings.token_ttl_seconds}
    encoded = _b64(json.dumps(payload, separators=(",", ":")).encode())
    signature = _b64(hmac.new(settings.effective_auth_secret.encode(), encoded.encode(), hashlib.sha256).digest())
    return f"{encoded}.{signature}"

def decode_token(token: str) -> dict:
    try:
        encoded, signature = token.split(".", 1)
        expected = _b64(hmac.new(settings.effective_auth_secret.encode(), encoded.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected): raise ValueError("signature")
        payload = json.loads(_unb64(encoded))
        if payload["exp"] <= time.time(): raise ValueError("expired")
        return payload
    except Exception as exc: raise HTTPException(401, "Invalid or expired session") from exc

def require_roles(*roles: str) -> Callable:
    def check(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> dict:
        if not credentials: raise HTTPException(401, "Authentication required")
        principal = decode_token(credentials.credentials)
        if principal.get("role") not in roles: raise HTTPException(403, "Insufficient role permission")
        return principal
    return check
