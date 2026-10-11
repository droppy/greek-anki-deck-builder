@rem Grade-2 deck for an 8-year-old. --interleave mixes the levels through the deck,
@rem so each day's new cards are varied instead of one level at a time. L15 (basic
@rem fractions) stays in; L16-21 are grade 3-5 material and are left out.
@rem Money is euros (L26-28); L24 counts US coins and is suspended in the kids' deck.
@rem Importing never moves cards Anki already has: to reorder unstudied cards, run
@rem anki_reorder_kids_math.py in Anki's debug console after importing.
@rem Keep --deck-name EXACTLY "Kids Math (Levels 1,2)" — GUID + note type derive from
@rem it, so renaming would orphan every card and reset the kids' progress.
python -m math_anki build-deck -l 1 -l 2 -l 4 -l 5 -l 6 -l 7 -l 8 -l 9 -l 10 -l 15 -l 22 -l 23 -l 25 -l 26 -l 27 -l 28 --interleave --age 8 --refresh --no-type-in --generate-missing -y --deck-name "Kids Math (Levels 1,2)" -o kids_math_updated.apkg
