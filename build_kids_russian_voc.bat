@rem Build Melissa's Russian vocabulary deck with embedded Russian TTS audio.
@rem One-time setup: pip install -e ".[tts]"
@rem Audio clips are cached in russian_dict_audio\ (subsequent runs reuse them).
@rem Keep --deck-name EXACTLY "Melissa Russian" to preserve Anki review progress.
python -m russian_dict build-deck --level all --age 8 --gender girl --generate-missing --with-audio -y --deck-name "Melissa Russian" -o russian_melissa.apkg
