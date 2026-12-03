@echo off
REM ===========================================================================
REM  Russian C1 deck  --  ASSEMBLE FROM CACHE ONLY
REM ===========================================================================
REM  Makes ZERO API calls. Costs nothing. Takes seconds.
REM  Repackages whatever is already in english_card_cache.sq3 into an .apkg.
REM
REM  Run this when you want to:
REM    - re-export the deck after a card template / CSS change
REM    - rebuild after a partial regenerate run
REM    - get a fresh .apkg without touching card content
REM
REM  It CANNOT change what is written on a card. To change card content you
REM  need build_rus_c1_regenerate.bat, which queries the LLM.
REM
REM  --deck-name MUST stay exactly "ru-c1". Note GUIDs, the notetype id and the
REM  deck id are all derived from that string. Change it and Anki treats every
REM  card as brand new: the deck duplicates and all review history resets.
REM  Verified against the shipped apkg - do NOT trust older names like
REM  "ru-eng c1", which match nothing.
REM ===========================================================================

python -m english_anki build-deck ^
  --lang ru ^
  --deck-name "ru-c1" ^
  --db english_words.sq3 ^
  --cache-db english_card_cache.sq3 ^
  -o english_c1_ru.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED - see the error above.
  exit /b 1
)

echo.
echo Built english_c1_ru.apkg from cache. No API calls were made.
echo Import it into Anki: File ^> Import. Existing cards update in place.
echo If a WARNING block is printed above, some words are missing or outdated -
echo it names them and gives the command that regenerates only those.
