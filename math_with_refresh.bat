@rem Levels were renumbered when fractions/visual were added. The kids' existing
@rem "Kids Math (Grade 1)" deck was built from the PRE-fractions numbering, where
@rem -l 1..6 included basic multiplication (now L10) and division (now L12).
@rem This set is the SUPERSET that updates every existing card (whichever way the
@rem deck was built) and extends with missing-number/subtract-within-20.
@rem Keep --deck-name EXACTLY "Kids Math (Grade 1)" — GUID + note type derive from
@rem it, so renaming would orphan every card and reset the kids' progress.
python -m math_anki build-deck -l 1 -l 2 -l 4 -l 5 -l 6 -l 7 -l 8 -l 9 -l 10 -l 15 -l 22 -l 23 -l 24 --age 8 --refresh --no-type-in --generate-missing -y --deck-name "Kids Math (Levels 1,2)" -o kids_math_updated.apkg