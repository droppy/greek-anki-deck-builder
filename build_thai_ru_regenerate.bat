@echo off
setlocal
REM ===========================================================================
REM  Thai from Scratch (RU)  --  REGENERATE VIA CLAUDE OPUS 5.5, THEN BUILD
REM ===========================================================================
REM  THIS SPENDS ANTHROPIC API CREDITS. Every missing or outdated card in scope
REM  is sent to claude-opus-5-5 and cached in thai_card_cache.sq3.
REM
REM  USAGE
REM    build_thai_ru_regenerate.bat                      A1, anthropic claude-opus-5-5, 16 workers
REM    build_thai_ru_regenerate.bat a2 16                Full A1+A2, anthropic, 16 workers
REM    build_thai_ru_regenerate.bat 1 2 agy              Stage 1 via Google One `agy` CLI
REM    build_thai_ru_regenerate.bat a1 8 gemini          A1 via Gemini Developer API
REM
REM  (See also dedicated build_thai_ru_agy.bat and build_thai_ru_gemini.bat)
REM
REM  RESUMABLE: uses --refresh, skipping cards already current for the chosen
REM  provider/model and prompt fingerprint. Safe to interrupt with Ctrl+C and re-run.
REM ===========================================================================

set TARGET=%~1
set WORKERS=%~2
set PROVIDER=%~3
set MODEL=%~4
if "%TARGET%"=="" set TARGET=a1
if "%PROVIDER%"=="" set PROVIDER=anthropic
if "%WORKERS%"=="" (
  if /i "%PROVIDER%"=="agy" (set WORKERS=2) else (set WORKERS=16)
)

set MODEL_ARG=
if not "%MODEL%"=="" set MODEL_ARG=--model %MODEL%

set FILTER_ARG=--level %TARGET%
for %%S in (0 1 2 3 4 5 6 7) do (
  if "%TARGET%"=="%%S" set FILTER_ARG=-s %%S
)

echo.
echo About to generate/refresh Thai cards:
echo   Scope:    %FILTER_ARG%
echo   Provider: %PROVIDER% %MODEL_ARG%
echo   Workers:  %WORKERS% parallel requests
echo   Deck:     Thai from Scratch (RU)
echo   Cache:    thai_card_cache.sq3
echo.
set /p CONFIRM="Type YES to proceed: "
if /i not "%CONFIRM%"=="YES" goto :cancelled

echo.
echo [1/2] Generating missing/outdated cards via %PROVIDER%...
python -m thai_anki generate ^
  --provider %PROVIDER% ^
  %MODEL_ARG% ^
  %FILTER_ARG% ^
  --refresh ^
  --workers %WORKERS% ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  --delay 0 ^
  -y

if errorlevel 1 (
  echo.
  echo GENERATE STOPPED. Every card finished so far is saved in thai_card_cache.sq3.
  echo Fix the cause above and re-run this script to resume where it stopped,
  echo or run build_thai_ru_from_cache.bat %TARGET% to package what is cached now.
  exit /b 1
)

echo.
echo [2/2] Building thai_from_scratch_ru.apkg from cache (with Thai neural TTS)...
python -m thai_anki build-deck ^
  --provider %PROVIDER% ^
  %MODEL_ARG% ^
  %FILTER_ARG% ^
  --deck-name "Thai from Scratch (RU)" ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  --with-audio ^
  -o thai_from_scratch_ru.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED, but all generated cards ARE saved in thai_card_cache.sq3.
  echo Run build_thai_ru_from_cache.bat %TARGET% to retry packaging for free.
  exit /b 1
)

echo.
echo Done! thai_from_scratch_ru.apkg is ready to import into Anki.
goto :eof

:cancelled
echo Cancelled. Nothing was sent to the API.
exit /b 1
