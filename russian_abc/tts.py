"""Backward-compatible shim re-exporting anki_common.tts."""
from anki_common.tts import DEFAULT_RU_VOICE, generate_tts_batch

__all__ = ["DEFAULT_RU_VOICE", "generate_tts_batch"]
