"""Deterministic Anki deck and model ID generation."""
import hashlib


def deck_id_from_name(name: str) -> int:
    """Generate a stable Anki deck ID from a deck name."""
    return int(hashlib.sha256(name.encode()).hexdigest()[:12], 16)


def model_id_from_name(name: str) -> int:
    """Generate a stable Anki model ID from a deck name."""
    return int(hashlib.sha256(f"model:{name}".encode()).hexdigest()[:12], 16)
