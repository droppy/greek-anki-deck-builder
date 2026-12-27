@echo off
setlocal
REM ===========================================================================
REM  Thai from Scratch (RU)  --  GENERATE VIA GEMINI API (AI STUDIO), THEN BUILD
REM ===========================================================================
REM  Uses Google AI Studio (`GEMINI_API_KEY` or `python -m thai_anki set-gemini-key`).
REM  Works with zero extra pip dependencies (direct HTTPS v1beta JSON REST).
REM
REM  USAGE
REM    build_thai_ru_gemini.bat                         A1, gemini-pro-latest, 8 workers
REM    build_thai_ru_gemini.bat 1 4 gemini-3.8-flash    Stage 1, 4 workers, Flash
REM    build_thai_ru_gemini.bat a2 8 gemini-4-carbon    Full A1+A2, Gemini 4 Carbon
REM ===========================================================================

set TARGET=%~1
set WORKERS=%~2
set MODEL=%~3
if "%TARGET%"=="" set TARGET=a1
if "%WORKERS%"=="" set WORKERS=8
if "%MODEL%"=="" set MODEL=gemini-pro-latest

set FILTER_ARG=--level %TARGET%
for %%S in (0 1 2 3 4 5 6 7) do (
  if "%TARGET%"=="%%S" set FILTER_ARG=-s %%S
)

echo.
echo About to generate/refresh Thai cards via Google Gemini API:
echo   Scope:    %FILTER_ARG%
echo   Provider: gemini (batch-size 4)
echo   Model:    %MODEL%
echo   Workers:  %WORKERS%
echo   Cache:    thai_card_cache.sq3
echo.
set /p CONFIRM="Type YES to proceed: "
if /i not "%CONFIRM%"=="YES" goto :cancelled

echo.
echo [1/2] Generating missing/outdated cards via Gemini API...
python -m thai_anki generate ^
  --provider gemini ^
  --model %MODEL% ^
  %FILTER_ARG% ^
  --batch-size 4 ^
  --refresh ^
  --workers %WORKERS% ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  -y

if errorlevel 1 (
  echo.
  echo GENERATE STOPPED. Every finished batch is saved in thai_card_cache.sq3.
  echo Re-run to continue, or run build_thai_ru_from_cache.bat %TARGET%.
  exit /b 1
)

echo.
echo [2/2] Building thai_from_scratch_ru.apkg from cache (with Thai neural TTS)...
python -m thai_anki build-deck ^
  --provider gemini ^
  --model %MODEL% ^
  %FILTER_ARG% ^
  --deck-name "Thai from Scratch (RU)" ^
  --db thai_words.sq3 ^
  --cache-db thai_card_cache.sq3 ^
  --with-audio ^
  -o thai_from_scratch_ru.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED, but generated cards ARE cached.
  exit /b 1
)

echo.
echo Done! thai_from_scratch_ru.apkg is ready to import into Anki.
goto :eof

:cancelled
echo Cancelled.
exit /b 1
