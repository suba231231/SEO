from datetime import datetime, timedelta, timezone
import uuid
import jwt
import pytest
from fastapi import HTTPException

from app.config import Settings
from app.logging import redact_sensitive_fields
from app.security.auth import create_access_token, decode_access_token
from app.security.passwords import hash_password, verify_password
from app.security.rate_limit import RateLimiter


def test_argon2id_hashing_and_verification() -> None:
    hashed = hash_password("CorrectHorseBatteryStaple!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("CorrectHorseBatteryStaple!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password("anything", "not-a-valid-hash") is False


def test_jwt_create_decode_and_tamper_rejection() -> None:
    settings = Settings(jwt_secret_key="a" * 40, jwt_expire_minutes=30)
    uid = uuid.uuid4()
    token = create_access_token(uid, "user", settings)
    payload = decode_access_token(token, settings)
    assert payload["sub"] == str(uid)
    assert payload["role"] == "user"

    # Tampered signature
    tampered = token[:-4] + "xxxx"
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(tampered, settings)

    # Expired token
    expired_payload = {
        "sub": str(uid),
        "role": "user",
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
    }
    expired_token = jwt.encode(
        expired_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired_token, settings)


def test_log_redaction() -> None:
    event = {
        "event": "login_attempt",
        "password": "my-secret-password",
        "jwt_secret_key": "supersecret",
        "authorization": "Bearer abc",
        "user_email": "alice@example.com",
    }
    redacted = redact_sensitive_fields(None, "info", event)
    assert redacted["password"] == "[REDACTED]"
    assert redacted["jwt_secret_key"] == "[REDACTED]"
    assert redacted["authorization"] == "[REDACTED]"
    assert redacted["user_email"] == "alice@example.com"


@pytest.mark.asyncio
async def test_rate_limiter_blocks_after_limit() -> None:
    limiter = RateLimiter(redis_url=None)
    for _ in range(3):
        await limiter.check_rate_limit("login:1.2.3.4", limit=3, window_seconds=60)
    with pytest.raises(HTTPException) as exc_info:
        await limiter.check_rate_limit("login:1.2.3.4", limit=3, window_seconds=60)
    assert exc_info.value.status_code == 429
    assert "Retry-After" in exc_info.value.headers
