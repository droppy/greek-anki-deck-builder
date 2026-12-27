"""Shared API key management via OS credential store (keyring) + env vars."""
import os
from typing import Optional

import keyring

KEYRING_SERVICE = "greek-anki"
KEYRING_USERNAME = "anthropic-api-key"

OPENAI_KEYRING_SERVICE = "russian-abc"
OPENAI_KEYRING_USERNAME = "openai-api-key"

GEMINI_KEYRING_SERVICE = "greek-anki"
GEMINI_KEYRING_USERNAME = "gemini-api-key"


def get_api_key() -> Optional[str]:
    """Resolve Anthropic API key: keyring first, then ANTHROPIC_API_KEY env var."""
    key = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
    if key:
        return key
    return os.environ.get("ANTHROPIC_API_KEY")


def store_api_key(key: str) -> None:
    """Store Anthropic API key in the OS credential store."""
    keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, key)


def delete_api_key() -> None:
    """Remove stored Anthropic API key from the OS credential store."""
    try:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass


def get_openai_key() -> Optional[str]:
    """Resolve OpenAI API key: keyring first, then OPENAI_API_KEY env var."""
    key = keyring.get_password(OPENAI_KEYRING_SERVICE, OPENAI_KEYRING_USERNAME)
    if key:
        return key
    return os.environ.get("OPENAI_API_KEY")


def store_openai_key(key: str) -> None:
    """Store OpenAI API key in the OS credential store."""
    keyring.set_password(OPENAI_KEYRING_SERVICE, OPENAI_KEYRING_USERNAME, key)


def delete_openai_key() -> None:
    """Remove stored OpenAI API key from the OS credential store."""
    try:
        keyring.delete_password(OPENAI_KEYRING_SERVICE, OPENAI_KEYRING_USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass


def get_gemini_key() -> Optional[str]:
    """Resolve Gemini API key: keyring first, then GEMINI_API_KEY / GOOGLE_API_KEY env vars."""
    key = keyring.get_password(GEMINI_KEYRING_SERVICE, GEMINI_KEYRING_USERNAME)
    if key:
        return key
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")


def store_gemini_key(key: str) -> None:
    """Store Gemini API key in the OS credential store."""
    keyring.set_password(GEMINI_KEYRING_SERVICE, GEMINI_KEYRING_USERNAME, key)


def delete_gemini_key() -> None:
    """Remove stored Gemini API key from the OS credential store."""
    try:
        keyring.delete_password(GEMINI_KEYRING_SERVICE, GEMINI_KEYRING_USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass
