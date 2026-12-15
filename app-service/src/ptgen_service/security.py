"""Security primitives: password hashing, tokens, signing, redaction, paths."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

from .errors import AuthenticationError, ValidationError

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
DKLEN = 64
SALT_BYTES = 16
PASSWORD_MIN = 12
PASSWORD_MAX = 1024
TOKEN_BYTES = 32

_SECRET_PATTERN = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key|authorization|credential)\b(\s*[:=]\s*)(\S+)"
)
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def validate_password(password: str) -> None:
    if not isinstance(password, str):
        raise ValidationError("PASSWORD_POLICY", "Password must be text")
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        raise ValidationError("PASSWORD_POLICY", f"Password must be {PASSWORD_MIN}-{PASSWORD_MAX} characters")
    if not password.strip():
        raise ValidationError("PASSWORD_POLICY", "Password must not be blank")


def hash_password(password: str) -> str:
    validate_password(password)
    salt = os.urandom(SALT_BYTES)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=DKLEN)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = encoded.split("$")
        if scheme != "scrypt":
            return False
        candidate = hashlib.scrypt(
            str(password).encode("utf-8"),
            salt=_unb64(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(_unb64(digest)),
        )
        return hmac.compare_digest(candidate, _unb64(digest))
    except (ValueError, TypeError):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def token_hash(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def constant_time_equal(first: str, second: str) -> bool:
    return hmac.compare_digest(str(first), str(second))


def sign_payload(secret: str, payload: str) -> str:
    encoded = _b64(payload.encode("utf-8"))
    signature = hmac.new(secret.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def verify_signed_payload(secret: str, token: str) -> str:
    try:
        encoded, signature = token.rsplit(".", 1)
    except (AttributeError, ValueError) as exc:
        raise AuthenticationError("SIGNED_TOKEN_INVALID", "Invalid signed token") from exc
    expected = hmac.new(secret.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise AuthenticationError("SIGNED_TOKEN_INVALID", "Invalid signed token")
    try:
        return _unb64(encoded).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise AuthenticationError("SIGNED_TOKEN_INVALID", "Invalid signed token payload") from exc


def redact(text: str) -> str:
    return _SECRET_PATTERN.sub(r"\1\2<redacted>", str(text))


def safe_filename(name: str) -> str:
    if not isinstance(name, str) or not name or len(name) > 255:
        raise ValidationError("FILENAME_INVALID", "Filename must be 1-255 characters")
    if name in (".", "..") or Path(name).name != name or "/" in name or "\\" in name:
        raise ValidationError("FILENAME_INVALID", "Filename must not contain a path")
    if _CONTROL.search(name):
        raise ValidationError("FILENAME_INVALID", "Filename must not contain control characters")
    return name


def ensure_within(root: str | Path, candidate: str | Path) -> Path:
    root_path = Path(root).resolve()
    raw = Path(candidate)
    target = (raw if raw.is_absolute() else root_path / raw).resolve()
    try:
        target.relative_to(root_path)
    except ValueError as exc:
        raise ValidationError("PATH_OUTSIDE_ROOT", "Path escapes the storage root") from exc
    return target
