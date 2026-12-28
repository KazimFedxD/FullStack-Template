from __future__ import annotations

import logging
from typing import Any

from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from utils.sanitizer import mask_email

from .models import AuthAcc, VerificationToken

logger = logging.getLogger("usermanagement")


def serialize_user(user: AuthAcc) -> dict[str, Any]:
    return {
        "user_id": str(user.id),
        "user_email": user.email,
        "username": user.username,
        "verified": user.verified,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
    }


def issue_verification_token(user: AuthAcc, reason: str) -> str:
    token = VerificationToken(user=user, reason=reason)
    return token.generate_token(new=True)


def revoke_user_sessions(user: AuthAcc) -> int:
    revoked = 0
    outstanding_tokens = OutstandingToken.objects.filter(user=user)

    for outstanding_token in outstanding_tokens:
        try:
            BlacklistedToken.objects.get_or_create(token=outstanding_token)
            revoked += 1
        except Exception as exc:
            logger.warning(
                "Failed to blacklist token %s for user_id=%s: %s",
                getattr(outstanding_token, "id", "unknown"),
                user.id,
                exc,
            )

    return revoked


__all__ = [
    "issue_verification_token",
    "mask_email",
    "revoke_user_sessions",
    "serialize_user",
]
