"""Tests for password hashing, HS256 JWT tokens, and production config guards."""

from __future__ import annotations

import os
import time
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app.config import load_settings
from backend.app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


class SecurityTests(unittest.TestCase):
    def test_password_hash_and_verify(self) -> None:
        hashed = hash_password("Therapist@123")
        self.assertTrue(hashed.startswith("pbkdf2_sha256$"))
        self.assertTrue(verify_password("Therapist@123", hashed))
        self.assertFalse(verify_password("WrongPassword", hashed))
        self.assertFalse(verify_password("Therapist@123", "malformed-hash"))

    def test_jwt_create_and_decode(self) -> None:
        secret = "unit-test-secret-key-123"
        token = create_access_token(
            user_id=42,
            role="therapist",
            email="dr@example.com",
            secret_key=secret,
            ttl_seconds=120,
        )
        claims = decode_access_token(token, secret)
        self.assertEqual(claims["sub"], "42")
        self.assertEqual(claims["role"], "therapist")
        self.assertEqual(claims["email"], "dr@example.com")

    def test_jwt_rejects_tampered_and_expired_tokens(self) -> None:
        secret = "unit-test-secret-key-123"
        token = create_access_token(1, "client", "u@example.com", secret, ttl_seconds=60)
        header, payload, sig = token.split(".")
        tampered = f"{header}.{payload}.{'A' * len(sig)}"
        with self.assertRaises(HTTPException) as ctx:
            decode_access_token(tampered, secret)
        self.assertEqual(ctx.exception.status_code, 401)

        expired = create_access_token(1, "client", "u@example.com", secret, ttl_seconds=-10)
        with self.assertRaises(HTTPException) as exp_ctx:
            decode_access_token(expired, secret)
        self.assertEqual(exp_ctx.exception.status_code, 401)

    def test_production_requires_custom_secret_key(self) -> None:
        with patch.dict(os.environ, {"MINDCARE_ENV": "production", "MINDCARE_SECRET_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                load_settings()

        with patch.dict(
            os.environ,
            {"MINDCARE_ENV": "production", "MINDCARE_SECRET_KEY": "real-prod-secret-" + str(time.time())},
            clear=False,
        ):
            settings = load_settings()
            self.assertEqual(settings.env, "production")


if __name__ == "__main__":
    unittest.main()
