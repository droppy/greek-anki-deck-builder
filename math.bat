@rem Grade-2 deck for an 8-year-old (cache-only for existing hints, generates only missing).
@rem Use math_with_refresh.bat when you intentionally want to regenerate ALL cached hints via API.
@rem --interleave mixes the levels through the deck, so each day's new cards are varied.
@rem L15 (basic fractions) stays in; L16-21 are grade 3-5 material and are left out.
@rem Money is euros (L26-28); L24 counts US coins and is suspended in the kids' deck.
@rem Keep --deck-name EXACTLY "Kids Math (Levels 1,2)" -- GUID + note type derive from
@rem it, so renaming would orphan every card and reset the kids' progress.
python -m math_anki build-deck -l 1 -l 2 -l 4 -l 5 -l 6 -l 7 -l 8 -l 9 -l 10 -l 15 -l 22 -l 23 -l 25 -l 26 -l 27 -l 28 --interleave --age 8 --no-type-in --generate-missing -y --deck-name "Kids Math (Levels 1,2)" -o kids_math_updated.apkg
