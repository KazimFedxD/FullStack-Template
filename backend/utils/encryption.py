from __future__ import annotations

import logging
import os

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("utils")
security_logger = logging.getLogger("security")

ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")

if not ENCRYPTION_KEY:
    logger.warning("Encryption key not set in .env file, generating a new one")
    key = Fernet.generate_key()
    with open(".env", "a") as f:
        f.write(f"\nENCRYPTION_KEY={key.decode()}")
    ENCRYPTION_KEY = key.decode()


def encrypt(text: str) -> str:
    """Encrypt text using Fernet encryption."""
    try:
        fernet = Fernet(ENCRYPTION_KEY)
        return fernet.encrypt(text.encode()).decode()
    except Exception:
        logger.exception("Failed to encrypt payload")
        raise


def decrypt(text: str) -> str:
    """Decrypt text using Fernet encryption."""
    try:
        fernet = Fernet(ENCRYPTION_KEY)
        return fernet.decrypt(text.encode()).decode()
    except InvalidToken:
        security_logger.warning("Decryption failed: invalid or tampered Fernet token")
        raise
    except Exception:
        logger.exception("Unexpected error during decryption")
        raise
