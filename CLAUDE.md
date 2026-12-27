# Anki Deck Generator Suite

Multi-tool project for generating Anki flashcard decks using Claude API. Each tool is a separate Python package with its own CLI, sharing the same repo and dependencies.

## Project Structure

```
greek-anki/
├── greek_anki/                      # Greek vocabulary deck generator
│   ├── __init__.py                  # Version
│   ├── __main__.py                  # python -m greek_anki entrypoint
│   ├── cli.py                       # Click CLI — all commands
│   ├── anki_deck.py                 # APKG read (zstd+SQLite) and write (genanki)
│   ├── freq_list.py                 # Frequency list SQLite management (FreqDB)
│   ├── claude_generator.py          # Claude API card generation
│   ├── card_cache.py                # Card cache (SQLite) — persists generated cards
│   ├── matcher.py                   # Greek word normalization and fuzzy matching
│   └── config.py                    # Constants: deck/model IDs, function words, templates
├── math_anki/                       # Kids math operations deck generator
│   ├── __init__.py                  # Version
│   ├── __main__.py                  # python -m math_anki entrypoint
│   ├── cli.py                       # Click CLI — all commands
│   ├── config.py                    # Fields, CSS, templates, 24-level definitions (kind-tagged)
│   ├── problems.py                  # Problem protocol + int/missing/compare kinds + dispatcher
│   ├── fraction_problems.py         # FractionProblem + add/sub/simplify/multiply generators
│   ├── visual_problems.py           # VisualProblem + clock/shape/coin SVG builders
│   ├── euro_problems.py             # EuroProblem: count coins & notes (SVG), shop totals, change
│   ├── generator.py                 # Claude API: batch hints (per-kind prompt template)
│   ├── cache.py                     # SQLite cache (problem_key + age composite key)
│   └── deck_builder.py             # Assemble problems + hints into APKG (+ SVG→PNG media)
├── russian_abc/                     # Russian alphabet deck for English-speaking kids
│   ├── __init__.py                  # Version
│   ├── __main__.py                  # python -m russian_abc entrypoint
│   ├── cli.py                       # Click CLI — all commands
│   ├── config.py                    # Fields, CSS, card templates
│   ├── letters.py                   # 33 Russian letters with phonetic data
│   ├── generator.py                 # Claude API (mnemonics) + DALL-E (images)
│   ├── cache.py                     # SQLite cache (letter + age + gender key)
│   └── deck_builder.py             # Assemble APKG with embedded images
├── russian_dict/                     # Russian vocabulary deck for English-speaking kids
│   ├── __init__.py                  # Version
│   ├── __main__.py                  # python -m russian_dict entrypoint
│   ├── cli.py                       # Click CLI — all commands
│   ├── config.py                    # Fields, CSS, card templates
│   ├── vocabulary.py                # 283 basic + 372 conversational, ordered by importance (tiered)
│   ├── grammar_presets.py           # Hand-written content + SVGs for 12 grammar concept cards
│   ├── generator.py                 # Claude API (skips API for pos=grammar; uses presets)
│   ├── cache.py                     # SQLite cache (word + age + gender key)
│   └── deck_builder.py             # Assemble APKG with SVG→PNG images
├── english_anki/                     # C1+ English vocabulary for Russian speakers
│   ├── __init__.py
│   ├── __main__.py                  # python -m english_anki entrypoint
│   ├── cli.py                       # Click CLI — all commands
│   ├── config.py                    # Fields (6), CSS, bidirectional card templates
│   ├── wordlists.py                 # Built-in: AWL (360), phrasal verbs (132), idioms (107)
│   ├── word_db.py                   # SQLite: unified word DB (built-in + user-added)
│   ├── card_cache.py                # SQLite cache keyed by normalized English word
│   ├── generator.py                 # Claude API: definitions, examples, collocations, synonyms
│   ├── deck_builder.py             # Assemble bidirectional APKG
│   └── normalizer.py                # English word normalization
├── prompts/
│   ├── card_prompt.txt              # Greek card prompt template
│   ├── math/
│   │   ├── hint_prompt.txt          # Arithmetic hint prompt (int/missing/compare, age-tunable)
│   │   ├── fraction_hint_prompt.txt # Fraction hint prompt (pizza/bar models, age-tunable)
│   │   ├── visual_hint_prompt.txt   # Clock/shape/money hint prompt (image described verbally)
│   │   ├── euro_hint_prompt.txt     # Euro money hint prompt (count / totals / change)
│   │   └── order_prompt.txt         # Pedagogical ordering prompt
│   ├── russian_abc/
│   │   ├── mnemonic_prompt.txt      # Letter mnemonic prompt (age/gender-tunable)
│   │   └── image_prompt.txt         # DALL-E image generation prompt template
│   ├── russian_dict/
│   │   └── word_prompt.txt          # Word card prompt (age/gender-tunable)
│   └── english/
│       └── card_prompt.txt          # C1+ English prompt (register, collocations, synonyms)
├── thai_anki/                        # From-scratch Thai deck for Russian speakers relocating to Thailand
│   ├── __init__.py
│   ├── __main__.py                  # python -m thai_anki entrypoint
│   ├── cli.py                       # Click CLI — stage/level/range filtering
│   ├── config.py                    # 8 stages, 3 note types, dual looped+loopless Thai CSS
│   ├── phonetics.py                 # Deterministic tone state machine, script unlock stage, 7 ร rules, G2P bridge
│   ├── script_data.py               # 18 Stage-0 ear pairs + 44 consonants + vowels + reading rules
│   ├── grammar_presets.py           # 25 Russian→Thai grammar concept cards with SVG Lego diagrams
│   ├── phrases.py                   # 80/20 male-biased Thailand relocation, wife & in-laws phrases
│   ├── lexicon_data.py              # Built-in ranked CEFR A1 & A2 Thailand vocabulary
│   ├── freq_db.py                   # SQLite lexicon + optional wordfreq/PyThaiNLP/CSV corpus expansion
│   ├── card_cache.py                # Fingerprinted SQLite cache (model + prompt_sha)
│   ├── generator.py                 # Parallel claude-opus-5-5 card & script-mnemonic generator
│   └── deck_builder.py              # Single-deck 3-model APKG assembler (dual-voice TTS, SVG→PNG, due=1..N)
├── prompts/thai/
│   ├── vocab_prompt_ru.txt          # Russian Thailand-relocation vocab & phrase prompt (80/20 male bias)
│   └── script_prompt_ru.txt         # Russian Thai glyph visual/lookalike mnemonic + SVG prompt
├── pyproject.toml                   # PEP 621 packaging (all entry points)
└── design.md                        # Greek deck design spec
```

## Shared Technical Details

- API keys stored via `keyring` in Windows Credential Manager (service: `greek-anki`, usernames: `anthropic-api-key` and `gemini-api-key`) — shared across tools; `anki_common/llm_providers.py` also supports headless Google Antigravity CLI (`agy -p`) authenticated via Google One OAuth sign-in
- All tools use the same `pyproject.toml` with separate entry points: `greek-anki`, `math-anki`, `russian-abc`, `russian-dict`, `english-anki`, `thai-anki`
- `genanki.Package(deck, media_files=[...])` supports embedding images/audio in APKG — media referenced in card HTML as `<img src="filename.png">`
- APKG media stored as indexed files (0, 1, 2...) with a JSON manifest mapping indices to filenames
- Claude API JSON extraction: Claude sometimes returns a single `{}` dict instead of a `[{}]` array, especially with small batches or opus models. All generators handle this with `if isinstance(results, dict): results = [results]` before validating. If adding a new generator, always include this fallback after `_extract_json()`.

## Greek Anki — Key Technical Details

- APKG files are ZIP archives; this deck uses `collection.anki21b` (zstd-compressed SQLite), not the plain `anki2` format
- `genanki` can only write new .apkg files — reading existing ones uses raw zstd decompression + sqlite3
- Fields in the SQLite `notes` table are delimited by `\x1f` (unit separator)
- The frequency CSV has Unicode issues: MICRO SIGN (U+00B5) and LATIN O (U+006F) mixed with Greek characters — `matcher.py` normalizes both
- 70+ normalized duplicates exist in the CSV; dedup happens during `import-freq`
- Deck ID: `1728801742169`, Model ID: `1722180007066`
- Fields (6 total): Front, Back, Example, Comment, Collocations, Etymology
- Comment contains conjugation + synonyms only; Collocations and Etymology are separate fields
- Card template: front shows `{{Back}}` (Greek), back reveals all fields

## Greek Anki Commands

```bash
# Run via: python -m greek_anki <command>
# Or if Scripts dir is on PATH: greek-anki <command>

# Phase 1 — no API key needed
import-freq CSV [--output DB]     # Import frequency CSV to SQLite
sync DB APKG                       # Mark freq words found in APKG as processed
status DB                          # Dashboard: coverage by range
pending DB [--range S E] [-n N]    # List unprocessed words
skip DB WORD... [--reason R]       # Mark words as skipped

# API key management
set-key                            # Store API key in OS credential store
clear-key                          # Remove stored API key

# Card generation — needs API key (keyring or ANTHROPIC_API_KEY env var)
preview WORD [--model M]           # Dry run card generation
add WORD... [--apkg APKG] [--freq-db DB] [--model M]  # Generate cards, review, write APKG
add-batch DB APKG -n COUNT [--range S E] [--delay D]  # Batch random pending words from frequency list
enrich APKG [-n N] [--model M]     # Backfill empty fields (default) or all fields (--full)
refresh WORD... [--apkg APKG]      # Regenerate all fields for existing cards (same GUID), updates cache
export APKG [-o FILE]              # Export all cards as CSV

# Shareable decks — generate once, assemble any combination
build-deck DB --range S E [--deck-name NAME] [-o FILE] [--generate-missing]  # Assemble APKG from cache
cache-status [--freq-db DB] [--range S E]  # Show cache coverage stats
```

## Environment

- Python 3.11+ (tested with 3.14)
- Install: `pip install -e .`
- API key: run `python -m greek_anki set-key` to store securely in Windows Credential Manager (preferred), or set `ANTHROPIC_API_KEY` env var as fallback
- Windows: set `PYTHONIOENCODING=utf-8` if unicode output breaks

## Typical Workflows

```powershell
# After a lesson — add new words (simplest form)
python -m greek_anki add αίτηση πρόταση κίνηση

# With duplicate check + frequency tracking
python -m greek_anki add αίτηση πρόταση κίνηση --apkg AZ_greek_words_new_fields.apkg --freq-db freq_list.sq3

# Skip interactive review (auto-accept all)
python -m greek_anki add αίτηση πρόταση --no-review

# Quick preview without writing anything
python -m greek_anki preview διπλός
```

Output is a timestamped `.apkg` file (e.g. `AZ_update_2026-02-15_182518.apkg`) — import it into Anki via File > Import.

### Building shareable decks for friends

Use `build-deck` (not `add-batch`) — it ignores word processing status and doesn't mutate the frequency DB.

```powershell
# Generate top-1000 deck in one command (API calls + cache + APKG)
python -m greek_anki build-deck freq_list.sq3 --range 1 1000 --generate-missing -y

# Build top-3000 (only 2000 new API calls, first 1000 already cached)
python -m greek_anki build-deck freq_list.sq3 --range 1 3000 --generate-missing -y

# Rebuild any range from cache (no API calls)
python -m greek_anki build-deck freq_list.sq3 --range 1 1000 --deck-name "Greek Top 1000"

# Check cache coverage
python -m greek_anki cache-status --freq-db freq_list.sq3 --range 1 5000
```

---

## Math Anki — Kids Math Deck Generator

### Key Details

- Problems generated deterministically; Claude API generates only hints, fun facts, and difficulty ratings
- **28 levels, L1-24 ordered by difficulty for a grade 1-3 child; L25-28 appended later so existing level numbers in `math.bat` don't shift** (run `python -m math_anki levels` for the live list with counts). Five problem **kinds**, each a dataclass implementing a shared `Problem` protocol (`key`, `kind`, `op`, `display`, `prompt_text`, `answer_label`, `problem_html`, `answer_html`):
  - **int** (`problems.MathProblem`): L1-3 within 10, L5-6 within 20, L8-9 within 100, L10-11 multiplication, L12 division, L14 mixed, L25 grade-2 division (÷1, n÷n, halving, then ÷3-÷5 with answers to 5; same keys as L12 so the two never duplicate)
  - **missing** (`problems.MissingProblem`): L4 missing addend (`3 + ? = 7`), L13 missing factor (`? × 4 = 12`)
  - **compare** (`problems.CompareProblem`): L7 `45 ? 54` → `<`/`>`/`=`
  - **fraction** (`fraction_problems.FractionProblem`): L15-16 add/sub like-denominators (small/big), L17-18 simplify (small/big), L19-20 multiply (small/big), L21 add/sub unlike-denominators (advanced)
  - **time/shape/money** (`visual_problems.VisualProblem`): L22 clocks, L23 2D shapes, L24 coins (US: quarter/dime/nickel/penny, the US grade-2 standard)
  - **euro** (`euro_problems.EuroProblem`): L26 count coins & notes (SVG at true relative size and colour), L27 shopping totals, L28 change. Each runs in stages (cents → whole euros → mixed; 50c steps before 10c). The kids use euros, so L24 is suspended in their deck. Keys are `eur:`-prefixed and must contain **no spaces**: `normalize_problem_key` strips spaces and `get_batch` returns the stripped keys, so a key with a space never finds its hint
- **Fraction policy: "keep the denominator"** — like-denominator add/sub answers are NOT auto-reduced (`1/4 + 1/4 = 2/4`), so add/sub levels come *before* the simplify levels; multiply and unlike-denominator answers ARE reduced (`simplify_answer` flag controls this)
- `generate_problems(level)` dispatches on `level_def["kind"]` (default `"int"`); fraction/visual modules are imported lazily. Level schema is `kind`-specific — see the `LEVELS` comment in `config.py` (int: `ops`+`a_range`/`b_range` or `pairs`, optional `max_result`/`count`/`keep_order` (skip difficulty sorting); any kind: optional `keep` (fixed random subset of the level's cards; lower it to shrink a level, never lower `count`, which swaps in unseen cards); missing: `ops`+ranges; compare: `deltas`/`step`; fraction: `frac_op`/`denom_range`/`like`/`simplify_answer`; visual: `granularity_minutes`/`shapes`/`max_cents`)
- **Renumbering levels is safe**: cache is keyed by `(problem_key, age)` and GUIDs by `problem_key`, both independent of level number — renumbering does not invalidate cached hints or change Anki card identity. Same problem may recur across overlapping levels (e.g. L3 ⊃ L1+L2); a key always identifies one problem.
- **Fraction cache keys are `"f:"`-prefixed** (e.g. `f:1/4+2/4`, `f:simp:3/6`) so they never collide with integer keys like `6/2`
- Cache keyed by `(problem_key, age)` composite — different ages get different hint styles
- Cards have 4 fields: Problem, Answer, Hint, FunFact. **Visual cards need no extra field** — the `<img src="key.png">` lives in the Problem field HTML; `deck_builder` renders each problem's `svg` to PNG via `russian_abc.svg_renderer.render_svgs_batch` and embeds it as `genanki` media. Fractions render as stacked HTML (`.frac`/`.num`/`.den` CSS)
- **Front = bare problem; hint lives on the BACK only** (protects retrieval practice — a front hint invites peeking before the child attempts recall). The back shows Answer + Hint + FunFact.
- **Type-in answer**: `config.py` defines two template variants on ONE note type — standard and a `{{type:Answer}}` type-in front. `get_math_model(deck_name, type_in)` only swaps the template HTML; **model id, field list, and template name are identical either way, so flipping it and re-importing preserves Anki scheduling/progress**. `build_apkg(type_in=None)` auto-enables it only when every answer is plain text (int/missing decks); fraction/visual/compare answers carry HTML so it stays off. CLI: `--type-in/--no-type-in` (default auto). Note: type-in boxes only render in real review, NOT the desktop Preview dialog.
- **Progress-safe edits**: card identity is `genanki.guid_for(problem.key, deck_name)` + model id from `deck_name`. Changing field CONTENT (colors), template HTML (hint placement, type-in), and CSS are all non-structural — Anki updates notes in place by GUID and preserves scheduling ("changes to front/back template do not prevent updates"). **Never add/remove/rename/reorder fields or card templates** on an existing deck — that triggers "note type has changed" and skips updates.
- **Per-kind hint prompts**: `generator.py` groups uncached problems by family (int/missing/compare → `hint_prompt.txt`; fraction → `fraction_hint_prompt.txt`; time/shape/money → `visual_hint_prompt.txt`; eur_* → `euro_hint_prompt.txt`) and batches each with its template. Visual prompts describe the image verbally since Claude can't see the SVG. The euro prompt pins euro-only coin words and coin colours, and forbids coins that don't exist: early hints said "dimes", "silver 50c" and implied a 25c coin. To add a generator, keep the `if isinstance(results, dict): results = [results]` fallback after `_extract_json`.
- Kid-friendly CSS: Comic Sans, gradient background, operation-specific colors from the **Okabe-Ito colour-blind-safe palette** (+ bluish-green, − vermillion, × blue, ÷ reddish-purple, compare teal, simplify purple). The +/− pair no longer uses the red/green that red-green CVD can't distinguish; the operation symbol is always shown too, so colour is never the sole cue.
- **Fun facts are germane, not trivia**: the hint prompts steer `fun_fact` to reinforce the *specific* fact (a pattern/strategy, commutativity/fact-family, or a real-world anchor for that exact answer) rather than unrelated number trivia (avoids the "seductive details" effect that hurts learning).
- Batch API calls: 20 problems per request

### Math Anki Commands

```bash
# Run via: python -m math_anki <command>
levels                                              # Show all levels: name, grade, kind, card count
preview --level L [--count N] [--age AGE]           # Preview sample cards (any kind)
generate --level L... [--age AGE] [--refresh] [-y]  # Generate hints via Claude API
  # [--refresh/--force]        regenerate even cached hints, overwriting them (e.g. for improved prompts)
build-deck --level L... [--age AGE] [--image-dir D] [-o FILE]  # Assemble APKG (renders visual PNGs)
  # [--type-in/--no-type-in]   type-the-answer box (default: auto — on for number-only decks)
  # [--difficulty easy|medium|hard]  repeatable; keep only cards of that cached difficulty (booster)
  # [--interleave]           mix levels through the deck (each keeps its easy->hard order) instead of
  #                          level-by-level blocks; card order = Anki new-card position (genanki `due`)
  # [--refresh/--force]        regenerate ALL hints before building (overwrites cache), even if cached
cache-status [--level L] [--age AGE]                # Show cache coverage
set-key / clear-key                                 # API key management
```

### Typical Math Workflow

```powershell
# Grade-1 starter deck (also in math.bat)
python -m math_anki build-deck -l 1 -l 2 -l 3 -l 4 -l 5 -l 6 --age 7 --generate-missing -y -o math.apkg

# Fractions deck for a 3rd-grader (add/sub + simplify + multiply)
python -m math_anki build-deck -l 15 -l 16 -l 17 -l 18 -l 19 -l 20 --age 8 --generate-missing -y -o fractions.apkg

# Visual deck (clocks, shapes, money) — needs Playwright Chromium for SVG→PNG
python -m playwright install chromium   # one-time, if not already installed
python -m math_anki build-deck -l 22 -l 23 -l 24 --age 7 --generate-missing -y -o visual.apkg

# Refresh existing hints in place (e.g. after improving a prompt) — overwrites the
# cache, then re-import keeps the kids' progress (same keys + deck name).
# NOTE: levels were renumbered when fractions were added — the kids' "Grade 1"
# deck (built pre-fractions) maps to current levels 1,2,3,4,5,6,10,12 (10=basic
# multiplication, 12=division). Use that set + the EXACT original deck name.
python -m math_anki build-deck -l 1 -l 2 -l 3 -l 4 -l 5 -l 6 -l 10 -l 12 --age 7 --refresh -y \
  --deck-name "Kids Math (Grade 1)" -o kids_math_updated.apkg
# (or refresh the cache only, without building: `generate -l 5 -l 10 --age 7 --refresh -y`)

# "Hard facts" booster — only the hardest cards (e.g. 7×8, 6×8), as a SEPARATE deck.
# Use its own --deck-name so it never touches the main deck's card identity/progress.
python -m math_anki build-deck -l 10 -l 11 -l 12 --age 8 --difficulty hard \
  --deck-name "Math Hard Facts" --generate-missing -y -o hard_facts.apkg
```

> **Imports never reorder cards Anki already has** (verified with Anki 26.8.1: 0 of 227 existing new
> cards moved). To put unstudied cards in a new order, `anki_reorder_kids_math.py` is pasted into Anki's
> debug console after importing; it sets `due` only on cards with `type == 0 and reps == 0`. It was
> generated from a copy of the live collection, so regenerate it when levels are added. Beware: in Anki
> 26.8 the search `did:<id> is:new` ignores `is:new` and returns studied cards; search `"deck:NAME"`.
> Rehearse on a copy first: Anki's own library loads from `%LOCALAPPDATA%\Programs\Anki\app_packages`
> under a Python 3.13 (Anaconda's), e.g. `Collection(copy).import_anki_package(...)`.

> **Re-importing the kids' deck is progress-safe.** As long as `--deck-name` stays
> `"Kids Math (Grade 1)"` (see `math.bat`) and levels keep the same problem keys,
> re-running `build-deck` updates existing cards in place by GUID — colors, the
> new front layout, and the type-in box apply without resetting any review history.

### Testing

```bash
pip install -e ".[dev]"      # installs pytest
pytest tests/ -q             # deterministic problem-generation tests (no API)
```

---

## Russian ABC — Alphabet Deck for English-Speaking Kids

### Key Details

- 33 Russian letters defined in `letters.py` with IPA, English approximations, example words, and phonetic notes
- Claude API generates age/gender-tuned mnemonics connecting Cyrillic letter shapes and sounds to English
- Claude generates inline SVG illustrations per letter by default (free, embedded directly in card HTML)
- Optional DALL-E upgrade: `generate-images` creates PNG illustrations (~$1.32 for all 33 letters)
- SVG visual is generated together with mnemonics in a single `generate` step (no extra API call)
- Cache keyed by `(letter, age, gender)` composite — different age/gender combos get different content
- Cards have 6 fields: Letter, Name, Sound, Mnemonic, ExampleWord, Visual
- Letter-type-specific card backgrounds: warm gradient for vowels, cool for consonants, neutral for signs
- "Tricky friends" concept for letters that look like English but sound different (В=V, Н=N, Р=R, С=S)
- OpenAI API key stored separately in keyring (service: `russian-abc`, username: `openai-api-key`)
- `openai` is an optional dependency: `pip install -e ".[dalle]"`

### Russian ABC Commands

```bash
# Run via: python -m russian_abc <command>
alphabet                                                    # Show all 33 letters
generate [--age AGE] [--gender boy|girl|neutral] [-y]       # Generate mnemonics via Claude
generate-images [--age AGE] [--gender G] [--image-dir DIR]  # Generate DALL-E images
build-deck [--age AGE] [--gender G] [-o FILE]               # Assemble APKG
preview [--age AGE] [--gender G] [--count N]                # Preview cards
cache-status [--age AGE] [--gender G]                       # Cache coverage
set-key / clear-key                                         # Anthropic API key
set-openai-key / clear-openai-key                           # OpenAI API key (for DALL-E)
```

### Typical Russian ABC Workflow

```powershell
# Generate mnemonics + SVG visuals for a 6-year-old boy (default, free)
python -m russian_abc generate --age 6 --gender boy -y

# Build deck (SVG visuals included automatically)
python -m russian_abc build-deck --age 6 --gender boy --deck-name "Russian ABC for Max" -o abc_max.apkg

# Or all-in-one
python -m russian_abc build-deck --age 6 --gender girl --generate-missing -y -o abc.apkg

# Optional: upgrade visuals to DALL-E images (~$1.32 for all 33 letters)
python -m russian_abc set-openai-key
python -m russian_abc generate-images --age 6 --gender boy -y
python -m russian_abc build-deck --age 6 --gender boy -o abc_dalle.apkg  # DALL-E images take priority over SVG
```

---

## Russian Dict — Vocabulary Deck for English-Speaking Kids

### Key Details

- 283 basic words + 372 conversational words = 655 total, organized by 26 themes
- Two deck levels: `basic` (starter ~283 words) and `conversational` (extends to ~655)
- **Order is by IMPORTANCE for daily use**, not topical/alphabetical. Basic deck tiers:
  Tier 1 survival phrases (привет, мама, я, помоги мне) → Tier 2 grammar concepts →
  Tier 3 needs/feelings (хочу пить, болит живот) → Tier 4 asking teacher → Tier 5 commands →
  Tier 6 social play → topical expansion (verbs, adj, animals, food, etc.)
- Claude generates: kid-friendly translation with emoji, example sentence (RU+EN), sound mnemonic, SVG illustration
- Cards have 5 fields: Word, Translation, Example, Mnemonic, Visual
- SVG rendered to PNG via Playwright, same pipeline as russian_abc
- Cache keyed by `(word, age, gender)` — different ages/genders get different examples and mnemonics
- **Grammar concept cards** (`pos="grammar"`, theme=`grammar_concepts`): 12 hand-written cards
  explaining noun gender, adjective endings, verb conjugation, past-tense gender, plurals.
  Content + SVG diagrams live in `grammar_presets.py`; `generator.py` skips API calls and
  writes presets directly to cache (model="hand-written"). To add/edit a grammar card,
  add the entry in `vocabulary.py` AND a matching key in `GRAMMAR_PRESETS`.
- Themes: verbs, phrases, social, food, adjectives, school, animals, home, time, numbers, nature, school_phrases, family, body, clothes, playground, places, pronouns, grammar, needs, emotions, colors, grammar_concepts, commands, transport, people

### Russian Dict Commands

```bash
# Run via: python -m russian_dict <command>
words [--level basic|conversational|all]           # Show vocabulary by theme
generate [--level L] [--age AGE] [--gender G] [-y] # Generate cards via Claude
build-deck [--level L] [--age AGE] [-o FILE]       # Build APKG with SVG→PNG
preview [--level L] [--theme T] [--count N]        # Preview cards
cache-status [--age AGE] [--gender G]              # Cache stats
set-key                                            # Anthropic API key
```

### Typical Workflow

```powershell
# Basic deck for a 6-year-old boy
python -m russian_dict build-deck --level basic --age 6 --gender boy --generate-missing -y -o russian_basic.apkg

# Full deck (basic + conversational)
python -m russian_dict build-deck --level all --age 8 --gender girl --generate-missing -y -o russian_full.apkg
```

---

## English Anki — C1+ Vocabulary for Russian Speakers

### Key Details

- Target audience: 40+ year old software engineers, native Russian speakers, aiming for C1+
- Built-in word lists: AWL (360), phrasal verbs (278), idioms (243), parenting (44), household (45), workplace (43), health (44), emotions (45), social (38), cultural (38), relationships (37), finance (40) = 1255 unique words
- User-added words via `add` command — stored alongside built-in lists in unified SQLite DB
- Bidirectional cards: Recognition (EN→RU) + Recall (RU→EN) = 2 cards per word
- Cards have 6 fields: Word, Definition (RU+EN), Example (4 sentences — see the graded ladder below), Collocations, Synonyms (with nuanced distinctions in Russian), Register + usage notes
- Professional CSS: Georgia serif, monospace examples (familiar to engineers), dark mode support, register color-coded
- Recall card has blurred example hint (hover/tap to reveal) to avoid giving away the answer
- **Examples are a "growing up with your kids" ladder** — exactly 4 per card, in fixed order, each carrying a `level` field: `age 5-7`, `age 8-11`, `age 12-16`, `real life`. The target word stays C1+ in all four; only the SURROUNDING vocabulary climbs (A1-A2 → A2-B1 → B1-B2), then one unscripted adult moment drawn at random from ~20 everyday domains (kitchen, doctor, travel, neighbours, repairs, bureaucracy, ...). The prompt explicitly forbids defaulting to software/business/corporate settings — allowed only if the word genuinely lives there, and then in at most one of the four.
- `generator.render_fields()` prints the `level` as a small uppercase chip above each sentence, and a native-language translation under it when the example carries a `th`/`ru`/`native` key; cards cached before the graded prompt have neither and simply render without them, so the old cache stays valid
- Known quirk (pre-existing): the generated `collocations` LIST is never shown on the card — the Collocations field is repurposed to hold pronunciation + morphology. The list is still generated and shown in `preview`
- Multi-language support via `--lang` flag: definitions/synonyms in native language (default: ru)
- Prompt templates at `prompts/english/card_prompt_{lang}.txt` — `ru` and `th`, both on the graded ladder
- **The `th` deck (`Eng-Thai C1`) is deliberately leaner than `ru`:** its prompt does not emit `synonyms`, `thai_trap` or `cultural_note` at all, so the Synonyms block and the ⚠️/📖 notes inside Definition render as nothing. Its 4 examples use Thai level labels (`อายุ 5-7 ปี`, `อายุ 8-11 ปี`, `อายุ 12-16 ปี`, `ชีวิตจริง`) and each carries a `th` key — a Thai rendering of the same sentence, shown under the English in a Thai-capable font
- Card templates and the field list are IDENTICAL for every language — the leaner Thai card is achieved purely by leaving fields empty (`{{#Synonyms}}` hides an empty field). Never drop a field or template to slim a deck down; that breaks note identity
- Default model is `claude-opus-5` (`english_anki/config.py`) — nuance-heavy bilingual work, so the Opus tier is worth it here; override per-run with `--model`
- **Changing the prompt marks every card made from the old text as outdated** (see Card fingerprints below). `--refresh` on `generate` or `build-deck` regenerates just those; `--force` redoes everything. GUIDs are keyed on the normalized word, so re-importing the rebuilt APKG updates notes in place and keeps Anki scheduling
- To add a new language: create `card_prompt_{code}.txt` (e.g., `card_prompt_th.txt` for Thai)

### English Anki Commands

```bash
# Run via: python -m english_anki <command>

# Setup — import built-in word lists into database
import-lists [--category awl|phrasal|idiom|all]     # Load built-in lists (default: all)
  # --db DB          Word database path (default: english_words.sq3)

# Database info
status [--category C] [--db DB] [--cache-db DB]     # Dashboard: word counts by category + cache stats
pending [--category C] [-n N] [--db DB]              # List unprocessed words

# Hand-picked words — interactive add
add WORD... [--model M] [--lang LANG] [--no-review] [-o FILE]  # Generate, review, write APKG
  # --lang LANG      Native language for definitions (default: ru). Looks up card_prompt_{lang}.txt
  # --db DB          Word database path
  # --cache-db DB    Card cache path
  # Examples:
  #   python -m english_anki add ubiquitous eloquent albeit
  #   python -m english_anki add "break down" --lang th --no-review -o new_words.apkg

preview WORD [--model M] [--lang LANG]                # Dry run — show card, no caching

# Batch generation from lists
generate [--category C] [-n N] [--model M] [--lang LANG] [-y]  # Generate cards for pending words
  # --refresh        Regenerate cards that are MISSING or OUTDATED (made by a different prompt
  #                  template or model). Resumable: re-run after any interruption to continue.
  #                  Looks at ALL words in scope, not just pending ones.
  # --force          Regenerate EVERY word unconditionally (the old --refresh behaviour)
  # --workers/-j N   Parallel API requests, 1-32 (default 1 = sequential, unchanged behaviour)
  # --delay D        Delay between API batches (default: 1.0s; per worker when parallel)
  # --db DB          Word database path
  # --cache-db DB    Card cache path
  # Examples:
  #   python -m english_anki generate -c awl -n 50 -y
  #   python -m english_anki generate -c phrasal -y
  #   python -m english_anki generate --refresh -y -j 16 --delay 0   # full refresh, ~25 min

skip WORD... [--reason R] [--db DB]                   # Mark words as skipped

# Deck building
build-deck [--category C] [--deck-name NAME] [--lang LANG] [-o FILE]  # Build APKG from cache
  # --generate-missing   Generate uncached words before building
  # --refresh            Before building, regenerate missing + outdated cards (resumable)
  # --force              Before building, regenerate EVERY card unconditionally
  # --workers/-j N       Parallel API requests when generating, 1-32 (default 1)
  # Always builds from the WHOLE cache (a word whose regeneration failed keeps its old card),
  # and ends with a WARNING naming any word that has no card or an outdated one, plus the fix.
  # --model M            Claude model (if generating)
  # -y                   Skip confirmation
  # --db DB              Word database path
  # --cache-db DB        Card cache path
  # Examples:
  #   python -m english_anki build-deck -o english_c1.apkg
  #   python -m english_anki build-deck -c awl --deck-name "Academic English" -o awl.apkg
  #   python -m english_anki build-deck -c phrasal --generate-missing -y -o phrasal.apkg

cache-status [--cache-db DB]                           # Show card cache stats

# API key management (shared with other tools)
set-key                                                # Store Anthropic API key
clear-key                                              # Remove stored key
```

### Typical English Anki Workflows

```powershell
# Initial setup — load all built-in lists
python -m english_anki import-lists

# Check what's available
python -m english_anki status

# Generate a batch of AWL cards
python -m english_anki generate -c awl -n 50 -y

# Build AWL deck
python -m english_anki build-deck -c awl -o awl.apkg

# Add a word you encountered in a podcast
python -m english_anki add "push the envelope" ubiquitous

# Build a deck from everything cached
python -m english_anki build-deck -o english_all.apkg

# Use a different model
python -m english_anki add albeit --model claude-opus-5 --no-review

# After editing prompts/english/card_prompt_ru.txt — regenerate everything and
# rebuild. Same deck name + same words = Anki updates notes in place, progress kept.
python -m english_anki build-deck --refresh -y --deck-name "English C1+" -o english_c1.apkg

# Cheaper: refresh one category only
python -m english_anki generate -c idiom --refresh -y

# Thai deck — note the separate cache and the exact deck name
python -m english_anki build-deck --refresh -y --lang th --deck-name "Eng-Thai C1" \
  --cache-db english_card_cache_th.sq3 -o english_c1_thai_v2.apkg
```

### Live deck names (must match exactly — they key the GUIDs and notetype id)

| Deck | `--deck-name` | `--lang` | `--cache-db` | notes in deck |
|---|---|---|---|---|
| Russian | `ru-c1` | `ru` | `english_card_cache.sq3` | 1254 |
| Thai | `Eng-Thai C1` | `th` | `english_card_cache_th.sq3` | 1255 |

Confirmed by reading the GUIDs, deck id and notetype id straight out of the shipped `.apkg`
files. Do not guess them from filenames. (The old `build_rus_c1_deck.bat` said
`"ru-eng c1"` — matching nothing, so it would have duplicated the entire deck. It has been
deleted, along with `build_thai_c1_deck.bat`, in favour of the four scripts below.)

### Batch scripts — cache-only vs LLM, split on purpose

Each language deck has exactly two entry points. The split exists so that the free, instant,
idempotent operation can never be confused with the slow, billable, cache-overwriting one.

| Script | API calls | Cost | Time | What it does |
|---|---|---|---|---|
| `build_rus_c1_from_cache.bat` | none | free | seconds | Packages `english_card_cache.sq3` into `english_c1_ru.apkg` |
| `build_rus_c1_regenerate.bat [category\|all] [workers]` | one per word | ~$50-100 full | ~25 min full at 16 | `generate --refresh -j N` then build |
| `build_thai_c1_from_cache.bat` | none | free | seconds | Packages `english_card_cache_th.sq3` into `english_c1_thai.apkg` |
| `build_thai_c1_regenerate.bat [category\|all] [workers]` | one per word | ~$80-150 full | ~25 min full at 16 | `generate --refresh -j N` then build |

- **Cache-only builds cannot change card content**, only repackage it. Run them freely — after
  a template/CSS edit, or to finish a partial regenerate.
- **Regenerate scripts take an optional category** (`all`, `awl`, `phrasal`, `idiom`,
  `household`, `emotions`, `parenting`, `health`, `workplace`, `finance`, `social`, `cultural`,
  `relationships`, `travel`, `discourse`) and an optional **worker count** (1-32, default 16). Empty or `all` means
  every category (only the missing/outdated cards in it); a typed `YES` is required first. `all` exists so a worker count
  can be given without picking a category: `build_thai_c1_regenerate.bat all 32`.
- **Resumable.** The regenerate scripts use `--refresh`, which skips cards already current. After
  ANY interruption (Ctrl+C, crash, spend limit), run the same script again and it continues.
- Regenerate is deliberately **two steps** (`generate` writes the cache, `build-deck` reads it).
  If packaging fails, the expensive generation is already saved and the `_from_cache` script
  finishes the job for free.
- Thai costs more per word than Russian: Thai script is token-expensive on output and every
  example now carries a Thai translation too.
- `.bat` files must be saved **CRLF**. LF-only batch files misparse under `cmd.exe`.

### Card fingerprints — what "outdated" means, and why --refresh can resume

- Every cached card stores `model` and `prompt_sha` (`generator.prompt_fingerprint(lang)`: the
  first 16 hex chars of sha256 of the prompt template). A card is **current** when both equal
  what a new generation would use now. Otherwise it is **outdated**; a word with no row at all
  is **missing**. `generator.cache_freshness()` returns `(missing, outdated)`.
- Any byte change to `card_prompt_{lang}.txt`, whitespace included, makes every card from that
  language outdated. That's deliberate: a prompt edit is the reason to refresh.
- `--refresh` = regenerate missing + outdated, so re-running continues rather than restarting.
  `--force` = regenerate everything regardless.
- `prompt_sha` was added 2026-09-18. `CardCache` adds the column to older cache files when it
  opens them, and pre-existing rows start as NULL, which means outdated. On 2026-09-18, rows
  that provably came from the then-current prompt (model `claude-opus-5`, generated after the
  template's last modification, passing `_card_problem`) were stamped by a one-off script. The
  result: ru 936 current; th 1254 current + 3 outdated (`the apple doesn't fall far from the
  tree` from opus-4-6; `ubiquitous`, `albeit`, which are not in the word DB, so never built).

### Fail-fast on account errors

- `generator._is_fatal()` treats an API 400/401/403/404 as account-wide: every request in a run
  is the same shape except the word, so these are never about one word. The first one stops the
  run: no new requests start, those already sent are saved, then `FatalAPIError` is raised and
  the CLI prints a clear message and exits 1. The fix is to re-run with `--refresh`.
- Why: on 2026-09-18 a full ru refresh hit the workspace spend limit ("You have reached your
  specified API usage limits…", HTTP 400). Before this, every remaining word failed separately:
  319 errors and 319 missing cards.
- Validation failures (`_card_problem` → `ValueError`) and 429/5xx are **not** fatal. 429s and
  5xx are retried by the SDK; a bad card only fails that one word.
- **Output-filter blocks are not fatal either** (`_is_output_blocked`), whatever their status
  code. They concern one word's generated text; see "Output filter" below.

### Output filter ("Output blocked by content filtering policy")

- The API filters what Claude **writes**, not what you send. On 2026-09-18, `the apple doesn't
  fall far from the tree` was blocked 5 of 5 times, in both ru and th: an `APIStatusError`,
  HTTP 200, arriving mid-stream. Every visible block landed inside the `collocations` list,
  just as the full 8-word idiom was written out yet again. It also appears in all 4 examples,
  so that's ~10 verbatim copies per card. The content itself was harmless.
- Adding "in collocations, write `…` instead of the phrase" made 6 of 6 pass, with the idiom
  written 5-6 times instead of ~10. Conclusion: heavy verbatim repetition of one long phrase
  trips the filter. That's an inference from this experiment, not documented filter behaviour.
- Handling: `generate_card()` retries a blocked word with `OUTPUT_FILTER_HINT` appended, via
  `generate_cards_batch(extra_instructions=...)`, up to `CARD_ATTEMPTS`. The hint is **never
  in the template**, so `prompt_fingerprint` stays the same, the rescued card is stored as
  current, and no other card is affected. Putting the rule in the prompt file instead would
  change the fingerprint and mark all ~2500 cards across both decks outdated.
- If a word stays blocked even with the hint, it fails alone: it keeps its old card and is
  named in the end-of-run failed summary.

### 2026-09-18 incident — Russian cache recreated empty

- Before a full ru refresh, `english_card_cache.sq3` held 1254 sonnet-4-6 cards. Afterwards it
  held only the 936 cards that run produced. Every row's `created_at` equals the file's own
  creation time, and nothing in `english_anki` deletes rows or files. So the file was removed or
  renamed just before the run, outside the code. The 319 words the spend limit cut off therefore
  had no old card to fall back on.
- Both caches were backed up with SQLite's backup API as
  `english_card_cache.backup-2026-09-18.sq3` and `english_card_cache_th.backup-2026-09-18.sq3`,
  before the fingerprint migration touched them.

### Parallel generation (`--workers/-j`)

- Worker threads make **only the API calls**. Every `cache.store()` and progress line happens on
  the main thread, because `CardCache` holds one `sqlite3` connection, which must not cross
  threads. Keep it that way if you touch `_generate_parallel`.
- Words are fed to the pool **only as a slot frees up**, never queued inside it: at most N
  requests exist at once, and on Ctrl+C there is no backlog an idle thread could still start.
  Ctrl+C then waits for the requests already sent and caches them (they're billed regardless);
  a second Ctrl+C skips that. Waits are timed at 1s because an untimed wait can swallow Ctrl+C
  on Windows.
- One shared `Anthropic` client (`max_retries=8`) across threads. The SDK retries 429s with
  backoff and honours `retry-after`.
- Cost does not depend on N, only wall clock does. Measured ~15-20s per Opus 5 card. This
  account's Opus 5 limits, read from response headers on 2026-09-17: 10k requests/min, 10M input
  and 2M output tokens/min. One worker uses ~14k output tokens/min, so 32 is nowhere near the
  limit.
- `workers=1` is the original sequential path, unchanged.

### Broken-card guard

- Claude occasionally returns a card missing a required key. Observed: `break up` came back with
  **no `examples` key at all** (1 of 8 in one run). Without a guard, `--refresh` would silently
  overwrite a good cached card with that.
- `generate_card()` checks every result with `_card_problem()` (definition_en, a native
  definition, and a non-empty `examples` list whose items all have `en`). It retries up to
  `CARD_ATTEMPTS = 3`, then raises. The batch path records that as a failure: **not cached, old
  card kept**, and the word is named in the end-of-run `N failed:` summary.
- Both prompts also list `"examples"` as REQUIRED in their Rules section. Before, the examples
  spec lived only in its own section below the rules.
- The check deliberately does NOT require exactly 4 examples. In the 2026-09-18 run, 7 cards
  (`area`, `implicit`, `motive`, …) came back with the full 4-level ladder plus a 5th "real
  life" example. That's harmless extra content, and a strict count would have paid to redo them.

---

## Greek Anki — Development Notes

- `freq_list.py` processed states: 0=pending, 1=in_anki, 2=skipped
- Matching uses Levenshtein distance ≤ 1 for accent variations
- Auto-skip: ~48 function words (articles, prepositions, conjunctions, pronouns, particles) are marked as skipped during import
- Supplementary APKG strategy: tool generates new `.apkg` files, user imports them into Anki (safe merge)
- Tags applied to new cards: `auto-generated`, `added::YYYY-MM`, `pos::TYPE`, `freq::START-END`
- `add` command: `--apkg` and `--freq-db` are optional; without them it skips duplicate check / frequency tracking
- `add-batch` command: classic personal workflow — picks random pending words, checks duplicates against APKG, marks processed; for fresh shareable decks use `build-deck --generate-missing` instead
- Card cache (`card_cache.sq3`): SQLite DB storing generated card JSON by normalized Greek word; avoids redundant API calls across `add`, `add-batch`, `build-deck`, and `enrich`
- `build-deck` reads all words in rank range regardless of processed state (excludes only auto-skipped function words); uses deterministic deck ID from deck name
- `enrich` command: finds cards with any empty field (Example/Comment/Collocations/Etymology), fills only empty fields from cache or API; uses `--no-review` for bulk runs; `--full` overwrites all generated fields; preserves GUID so Anki updates in place
- `refresh` command: finds existing card by Back field, regenerates all other fields via API (force, bypasses cache), updates cache with new data, preserves GUID so Anki overwrites on import

---

## Thai Anki — From-Scratch Thai for Russian Speakers Relocating to Thailand

### Key Details

- Target persona: 41-year-old native Russian male (`ผม / ครับ`), married to a Thai spouse, preparing for everyday life and relocation in Thailand (~80% male speaker production / ~20% female interlocutor comprehension)
- **Three interchangeable LLM providers (`--provider` / `-p` or `THAI_ANKI_PROVIDER`, shared via `anki_common/llm_providers.py`):**
  - `agy`: Headless Google Antigravity CLI (`agy -p ... --output-format json`, piping prompts via `stdin` in an isolated empty temp `cwd`, default `batch_size=6`). Uses your personal **Google One (Google AI Pro / Ultra)** OAuth sign-in at zero extra API cost, supporting both Gemini 4 models (`gemini-4-carbon`, `gemini-4-neon`, etc.) and Antigravity's included Claude models (`--model claude-opus-5-5`)
  - `gemini`: Direct Google Gemini Developer API (`GEMINI_API_KEY` or `set-gemini-key`, default model `gemini-pro-latest`, default `batch_size=4`, zero extra pip dependencies needed)
  - `anthropic`: Direct Anthropic SDK (`ANTHROPIC_API_KEY` or `set-key`, default model `claude-opus-5-5`, default `batch_size=1`)
- **8-Stage Adult Spiral Curriculum (`Stages 0..7`)** interleaved inside **one unified Anki deck (`"Thai from Scratch (RU)"`)** via monotonic `due = 1..N` across **3 purpose-built Note Types**:
  - **Stage 0 (`A0`)**: 18 Ear & Articulatory Calibration minimal-pair cards (5 tones, `p` vs `pʰ` aspiration leveraging Russian tenuis `п/т/к`, vowel length, unreleased `-p̚/-t̚/-k̚`, initial `ง /ŋ/`, formal vs street `ร/ล`) with pitch-contour SVGs and dual male+female neural audio
  - **Stage 1 (`A1.1`)**: 7 everyday Mid-class consonants (`ก จ ด ต บ ป อ`) + 8 long vowels + all 4 tone marks (`่ ้ ๊ ๋`, 1-to-1 tone mapping) + 100% decodable anchor words
  - **Stage 2 (`A1.2`)**: 7 sonorants (`ง น ม ย ร ล ว`) + leading `ห นำ` + short/unwritten vowels + 4 special live vowels (`-ำ ใ- ไ- เ-า`) + core SVO, `ครับ/ค่ะ/คะ`, pronouns (`ผม/คุณ/พี่/ตัวเอง/คุณพ่อคุณแม่`), negation, questions
  - **Stage 3 (`A1.3`)**: 7 twin High/Low pairs (`ข/ค ฉ/ช ถ/ท ผ/พ ฝ/ฟ ส/ซ ฮ`) + diphthongs + Low-class `+1` tone shift + aspect/time bricks (`จะ`, `กำลัง`, `แล้ว`, `เคย`, `...หรือยัง`) + Thai money (`หมื่น = 10,000`) & 6-zone clock (`โมง/บ่าย/ทุ่ม/ตี`)
  - **Stage 4 (`A1.4`)**: 8 final consonant families (`แม่สะกด`) + clusters + **all 7 `ร` (`ro ruea`) rules/exceptions** (`Cr` clusters, `ทร → /s/`, silent `ร` in `จริง/สร้าง/เสร็จ/เศร้า`, `รร` *ro han*, final `-ร → -n`, silent `ร์` *karan*, vocalic `ฤ`) + 3 "to be" verbs (`เป็น/คือ/อยู่`), classifiers, and 3 "cans" (`ได้/เป็น/ไหว`)
  - **Stage 5 (`A1.5`)**: Remaining Pali/Sanskrit consonants (`ณ ญ ศ ษ ธ ภ ฎ ฏ ฐ ฑ ฒ ฆ ฬ ฌ` + obsolete `ฃ/ฅ`) unlocked directly inside everyday words (`คุณ`, `ภาษา`, `ภรรยา`, `โทรศัพท์`, `ธนาคาร`) + serial directionals & `ให้`
  - **Stage 6 (`A1`)**: Complete CEFR A1 frequency vocabulary & phrases (home/family/in-laws, street food customizations, 7-Eleven, PromptPay QR, Grab, clinics, pragmatic particles) — **3 sibling cards** (*Reading TH→RU*, *Audio-only Listening*, *Active Recall RU→TH*)
  - **Stage 7 (`A2`)**: CEFR A2 relocation expansion (rentals/contracts, condo juristic `นิติบุคคล`, AC/utility repairs, driving/U-turns/gas stations, banking, marriage visa & 90-day report, `การ-/ความ-/น่า-/ขี้-` compounds) — **2 sibling cards** (*Reading* + *Listening*, `RecallFlag=""`)
- **Strict Script-Unlock Invariant**: `freq_db.py` verifies `min_script_stage` (`phonetics.py`) for every Stage 1–5 item so zero untaught Thai characters ever appear during script acquisition
- **Deterministic Phonetics + `ร`-Rule Guard**: `phonetics.py` computes consonant classes, tone state machine rules, all 7 `ร` exceptions, and optional `PyThaiNLP`/`TLTK` G2P IPA *before* calling Claude, preventing LLM tone hallucinations
- **Dual Looped + Loopless Thai Typography**: Cards render traditional looped book script (`Noto Sans Thai Looped` / `Tahoma`) on Front and display a modern loopless signage preview (`Kanit` / `Leelawadee UI` / `Sukhumvit Set`) on Back; optional OFL `.ttf` files downloaded via `download-fonts` embed with Anki's `_` prefix
- **Thai Neural TTS (`anki_common.tts`)**: Consonants use deterministic `-อ` carrier syllables (`กอ, กอ ไก่`), vowels use `อ`-carriers (`อา, สระ อา`), male lines use `th-TH-NiwatNeural`, and female lines (`ค่ะ/คะ`) automatically switch to `th-TH-PremwadeeNeural`

### Thai Anki Commands

```bash
# Run via: python -m thai_anki <command>
providers                                           # Check readiness of anthropic, agy (Google One), and gemini
init-db [--import-corpus] [--max-words N]           # Seed built-in A1/A2 DB (+ optional wordfreq/PyThaiNLP expansion)
import-csv CSV [--db DB]                            # Import custom frequency CSV
curriculum [--stage S...]                           # Show 8-stage breakdown and card counts
status [-p anthropic|agy|gemini] [--model M]        # Coverage + cache freshness (current/outdated/missing)
preview [THAI...] [--stage S] [-n N] [--live] [-p P] # Inspect phonetics, ร-rules, and cached/live cards
add THAI... [-p P] [--level A1|A2] [--speaker M|F]  # Add new daily-life words/phrases + build APKG
skip THAI... [--reason R]                           # Mark entries skipped
generate [-p anthropic|agy|gemini] [--model M] [--stage S...] [--level a1|a2|script|all] [--batch-size B] [-j N]
build-deck [-p anthropic|agy|gemini] [--stage S...] [--level a1|a2|script|all] [-o FILE]
download-fonts                                      # Download OFL _NotoSansThaiLooped & _Kanit TTFs for embedding
cache-status                                        # Raw SQLite cache stats
set-key / clear-key                                 # Shared Anthropic API key management
set-gemini-key / clear-gemini-key                   # Shared Google AI Studio Gemini API key management
```

### Batch Scripts

| Script | Provider / Billing | What it does |
|---|---|---|
| `build_thai_ru_from_cache.bat [a1\|a2\|script\|0..7]` | none (LLM-free) | Packages `thai_card_cache.sq3` + presets + cached/free Thai TTS into `thai_from_scratch_ru.apkg` |
| `build_thai_ru_agy.bat [a1\|a2\|script\|0..7] [model] [workers]` | `agy` CLI (Google One plan) | Typed `YES` guard → resumable `generate -p agy --batch-size 6 --refresh` → `build-deck` |
| `build_thai_ru_gemini.bat [a1\|a2\|script\|0..7] [workers] [model]` | `gemini` REST (`GEMINI_API_KEY`) | Typed `YES` guard → resumable `generate -p gemini --batch-size 4 --refresh` → `build-deck` |
| `build_thai_ru_regenerate.bat [target] [workers] [provider] [model]` | `anthropic` default (or any `-p`) | Typed `YES` guard → resumable `generate --refresh -j N` → `build-deck` |
