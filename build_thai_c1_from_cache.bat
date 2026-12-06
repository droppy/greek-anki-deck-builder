@echo off
REM ===========================================================================
REM  Thai C1 deck  --  ASSEMBLE FROM CACHE ONLY
REM ===========================================================================
REM  Makes ZERO API calls. Costs nothing. Takes seconds.
REM  Repackages whatever is already in english_card_cache_th.sq3 into an .apkg.
REM
REM  Run this when you want to:
REM    - re-export the deck after a card template / CSS change
REM    - rebuild after a partial regenerate run
REM    - get a fresh .apkg without touching card content
REM
REM  It CANNOT change what is written on a card. To change card content you
REM  need build_thai_c1_regenerate.bat, which queries the LLM.
REM
REM  NOTE: cards cached before the graded-examples prompt still carry their old
REM  synonyms block and the warning / culture notes. Those disappear per word,
REM  only as each word gets regenerated. A cache-only build reproduces exactly
REM  what is cached today.
REM
REM  --deck-name MUST stay exactly "Eng-Thai C1". Note GUIDs, the notetype id
REM  and the deck id are all derived from that string. Change it and Anki
REM  treats every card as brand new: the deck duplicates and review history
REM  resets. Verified against the shipped apkg.
REM
REM  Thai uses its OWN cache file. Do not point this at the Russian cache.
REM ===========================================================================

python -m english_anki build-deck ^
  --lang th ^
  --deck-name "Eng-Thai C1" ^
  --db english_words.sq3 ^
  --cache-db english_card_cache_th.sq3 ^
  --with-audio ^
  -o english_c1_thai.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED - see the error above.
  exit /b 1
)

echo.
echo Built english_c1_thai.apkg from cache. No API calls were made.
echo Import it into Anki: File ^> Import. Existing cards update in place.
echo If a WARNING block is printed above, some words are missing or outdated -
echo it names them and gives the command that regenerates only those.
