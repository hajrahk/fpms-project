"""Creational Pattern: Factory Method for instantiating role-specific User entities."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional

from fpms.models.entities import Admin, Client, Freelancer, User


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256."""
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), actual_salt.encode("utf-8"), 100_000
    ).hex()
    return f"{actual_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected_digest)


class UserFactory:
    """Factory Method creating Client, Freelancer, or Admin instances."""

    @staticmethod
    def create_user(
        user_id: Optional[int],
        name: str,
        email: str,
        role: str,
        skills: str = "",
        password_hash: str = "",
    ) -> User:
        normalized_role = role.strip().lower()
        clean_name = name.strip()
        clean_email = email.strip().lower()
        clean_skills = skills.strip()

        if normalized_role == "client":
            return Client(
                user_id=user_id,
                name=clean_name,
                email=clean_email,
                role="Client",
                skills=clean_skills,
                password_hash=password_hash,
            )
        if normalized_role == "freelancer":
            return Freelancer(
                user_id=user_id,
                name=clean_name,
                email=clean_email,
                role="Freelancer",
                skills=clean_skills,
                password_hash=password_hash,
            )
        if normalized_role == "admin":
            return Admin(
                user_id=user_id,
                name=clean_name,
                email=clean_email,
                role="Admin",
                skills=clean_skills,
                password_hash=password_hash,
            )
        raise ValueError(f"Unsupported user role: '{role}'. Must be Client, Freelancer, or Admin.")
