@echo off
setlocal
REM ===========================================================================
REM  Thai from Scratch (RU)  --  GENERATE VIA GOOGLE ONE (`agy` CLI), THEN BUILD
REM ===========================================================================
REM  Uses your personal Google One (Google AI Pro / Ultra) subscription via the
REM  official headless Antigravity CLI (`agy -p ... --output-format json`).
REM  Supports BOTH frontier Gemini models (Carbon, Neon, Hydrogen) and
REM  Antigravity's included Claude models!
REM
REM  PREREQUISITE
REM    Install Antigravity CLI (`agy`) and run `agy` once to sign in with
REM    "Continue with Google". Check status with: python -m thai_anki providers
REM
REM  USAGE
REM    build_thai_ru_agy.bat                       A1 (Stages 0..6), default agy model, 2 workers
REM    build_thai_ru_agy.bat 1                     Stage 1 only, default agy model
REM    build_thai_ru_agy.bat a1 claude-opus-5-5    A1 using included Claude Opus 5.5
REM    build_thai_ru_agy.bat a2 gemini-4-carbon 3  Full A1+A2 using Gemini 4 Carbon, 3 workers
REM
REM  Batches 6 words per `agy -p` invocation to minimize CLI startup overhead
REM  and conserve your 5-hour / weekly Google One quota window.
REM  100% RESUMABLE: re-run anytime after Ctrl+C or a 5-hour quota reset.
REM ===========================================================================

set TARGET=%~1
set MODEL=%~2
set WORKERS=%~3
if "%TARGET%"=="" set TARGET=a1
if "%WORKERS%"=="" set WORKERS=2

set FILTER_ARG=--level %TARGET%
for %%S in (0 1 2 3 4 5 6 7) do (
  if "%TARGET%"=="%%S" set FILTER_ARG=-s %%S
)

set MODEL_ARG=
set MODEL_TEXT=default (from agy settings)
if not "%MODEL%"=="" (
  set MODEL_ARG=--model %MODEL%
  set MODEL_TEXT=%MODEL%
)

echo.
echo About to generate/refresh Thai cards via Antigravity CLI (`agy` / Google One):
echo   Scope:    %FILTER_ARG%
echo   Provider: agy (batch-size 6)
echo   Model:    %MODEL_TEXT%
echo   Workers:  %WORKERS%
echo   Cache:    thai_card_cache.sq3
echo.
set /p CONFIRM="Type YES to proceed: "
if /i not "%CONFIRM%"=="YES" goto :cancelled

echo.
echo [1/2] Generating missing/outdated cards via agy CLI...
python -m thai_anki generate ^
  --provider agy ^
  %MODEL_ARG% ^
  %FILTER_ARG% ^
  --batch-size 6 ^
  --refresh ^
  --workers %WORKERS% ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  -y

if errorlevel 1 (
  echo.
  echo GENERATE STOPPED. Every finished batch is saved in thai_card_cache.sq3.
  echo Re-run this same script anytime - e.g. after a 5h quota reset - to continue,
  echo or run build_thai_ru_from_cache.bat %TARGET% to package what is cached now.
  exit /b 1
)

echo.
echo [2/2] Building thai_from_scratch_ru.apkg from cache (with Thai neural TTS)...
python -m thai_anki build-deck ^
  --provider agy ^
  %MODEL_ARG% ^
  %FILTER_ARG% ^
  --deck-name "Thai from Scratch (RU)" ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  --with-audio ^
  -o thai_from_scratch_ru.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED, but generated cards ARE cached.
  echo Run build_thai_ru_from_cache.bat %TARGET% to retry packaging for free.
  exit /b 1
)

echo.
echo Done! thai_from_scratch_ru.apkg is ready to import into Anki.
goto :eof

:cancelled
echo Cancelled.
exit /b 1
