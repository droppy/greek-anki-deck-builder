@echo off
setlocal
REM ===========================================================================
REM  Thai C1 deck  --  REGENERATE VIA LLM, THEN BUILD
REM ===========================================================================
REM  THIS SPENDS MONEY. Every card in scope that is MISSING or OUTDATED is sent
REM  to the Claude API and its cached card is OVERWRITTEN. Outdated means it was
REM  made by a different prompt template or model than the current one.
REM
REM  Run this after editing prompts/english/card_prompt_th.txt. It is also what
REM  strips the old synonyms block and the warning / culture notes off a card,
REM  and what adds the graded age-range examples with their Thai translations.
REM  Those changes land per word, only for words this script has regenerated.
REM
REM  USAGE
REM    build_thai_c1_regenerate.bat                 ALL words, 16 parallel requests
REM    build_thai_c1_regenerate.bat awl             one category, 16 parallel
REM    build_thai_c1_regenerate.bat awl 32          one category, 32 parallel
REM    build_thai_c1_regenerate.bat all 8           ALL words, 8 parallel
REM
REM  Categories: all awl phrasal idiom household emotions parenting health
REM              workplace finance social cultural relationships travel discourse
REM
REM  WORKERS (2nd arg, 1-32, default 16) = API requests running at once.
REM  Cost is identical whatever you pick - the same tokens are spent - only the
REM  wall clock changes. Measured: ~15-20s per card, so ALL 1255 words take
REM  roughly 6 hours at 1 worker and roughly 25 minutes at 16.
REM  This account's Opus 5 limits (10k requests/min, 2M output tokens/min) are
REM  far above what 32 workers use. Any 429s are retried with backoff.
REM
REM  Thai costs more per word than Russian: Thai script is token-expensive on
REM  output, and every example now carries a Thai translation as well.
REM
REM  RESUMABLE: cards already up to date are skipped, so after ANY interruption -
REM  Ctrl+C, a crash, a spend limit - just run this same script again and it
REM  continues where it stopped. If the account runs out of money / hits its
REM  limit, the run stops at the first refusal instead of failing every word.
REM  Ctrl+C waits for requests already sent and saves them.
REM
REM  A word Claude answers with a broken card (e.g. no examples) is retried up
REM  to 3 times. If it never comes back whole it is reported at the end and its
REM  OLD cached card is kept, never overwritten with the broken one.
REM
REM  Two steps on purpose: generate writes to the cache, build reads from it.
REM  If the build step ever fails, the expensive generation work is already
REM  saved and build_thai_c1_from_cache.bat will finish the job for free.
REM
REM  Thai uses its OWN cache file. Do not point this at the Russian cache.
REM ===========================================================================

set CATEGORY=%~1
set WORKERS=%~2
if "%WORKERS%"=="" set WORKERS=16
if /i "%CATEGORY%"=="all" set CATEGORY=

if "%CATEGORY%"=="" goto :all
set SCOPE_ARG=-c %CATEGORY%
set SCOPE_TEXT=category "%CATEGORY%"
goto :confirm

:all
set SCOPE_ARG=
set SCOPE_TEXT=every missing or outdated card, all categories (up to approx 80-150 USD if all are)

:confirm
echo.
echo About to regenerate: %SCOPE_TEXT%
echo Workers:   %WORKERS% parallel requests
echo Deck:      Eng-Thai C1
echo Cache:     english_card_cache_th.sq3  (existing cards will be OVERWRITTEN)
echo.
set /p CONFIRM="Type YES to proceed: "
if /i not "%CONFIRM%"=="YES" goto :cancelled

echo.
echo [1/2] Querying Claude and rewriting the cache...
python -m english_anki generate ^
  %SCOPE_ARG% ^
  --refresh ^
  --workers %WORKERS% ^
  --lang th ^
  --db english_words.sq3 ^
  --cache-db english_card_cache_th.sq3 ^
  --delay 0 ^
  -y

if errorlevel 1 (
  echo.
  echo GENERATE STOPPED. Every card finished so far is saved.
  echo Fix the cause above, then run this same script again - it continues
  echo where it stopped and skips cards that are already done.
  echo To package what is done so far without the API: build_thai_c1_from_cache.bat
  exit /b 1
)

echo.
echo [2/2] Building the deck from cache (with cached/free English TTS audio)...
python -m english_anki build-deck ^
  --lang th ^
  --deck-name "Eng-Thai C1" ^
  --db english_words.sq3 ^
  --cache-db english_card_cache_th.sq3 ^
  --with-audio ^
  -o english_c1_thai.apkg

if errorlevel 1 (
  echo.
  echo BUILD FAILED, but the regenerated cards ARE cached.
  echo Run build_thai_c1_from_cache.bat to retry the packaging step for free.
  exit /b 1
)

echo.
echo Done. english_c1_thai.apkg is ready to import.
echo Deck name is unchanged, so Anki updates notes in place and keeps progress.
goto :eof

:cancelled
echo Cancelled. Nothing was sent to the API.
exit /b 1
