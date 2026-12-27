@echo off
setlocal
REM ===========================================================================
REM  Thai from Scratch (RU)  --  ASSEMBLE FROM CACHE ONLY
REM ===========================================================================
REM  Makes ZERO Claude API calls. Costs nothing in LLM tokens.
REM  Repackages whatever is in thai_card_cache.sq3 + deterministic presets
REM  (and cached/free Edge-TTS Thai neural audio) into thai_from_scratch_ru.apkg.
REM
REM  USAGE
REM    build_thai_ru_from_cache.bat            default: --level a1 (Stages 0..6)
REM    build_thai_ru_from_cache.bat a2         full A1 + A2 (Stages 0..7)
REM    build_thai_ru_from_cache.bat script     Stages 0..5 ear + alphabet + rules
REM    build_thai_ru_from_cache.bat 0          single stage 0..7
REM
REM  --deck-name MUST stay "Thai from Scratch (RU)" so note GUIDs, model IDs,
REM  and deck ID remain stable and Anki updates notes in place on re-import.
REM ===========================================================================

set TARGET=%~1
if "%TARGET%"=="" set TARGET=a1

set FILTER_ARG=--level %TARGET%
for %%S in (0 1 2 3 4 5 6 7) do (
  if "%TARGET%"=="%%S" set FILTER_ARG=-s %%S
)

python -m thai_anki build-deck ^
  %FILTER_ARG% ^
  --deck-name "Thai from Scratch (RU)" ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  --with-audio ^
  -o thai_from_scratch_ru.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED - see the error above.
  exit /b 1
)

echo.
echo Built thai_from_scratch_ru.apkg (%FILTER_ARG%) from cache. Zero Claude API calls made.
echo Import into Anki via File ^> Import. Existing cards update in place.
