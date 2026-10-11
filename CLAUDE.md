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
├── pyproject.toml                   # PEP 621 packaging (all entry points)
└── design.md                        # Greek deck design spec
```

## Shared Technical Details

- API key stored via `keyring` in Windows Credential Manager (service: `greek-anki`, username: `anthropic-api-key`) — shared by all tools
- All tools use the same `pyproject.toml` with separate entry points: `greek-anki`, `math-anki`, `russian-abc`, `russian-dict`, `english-anki`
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
- `openai` is an optional dependency: `pip install -e ".[images]"`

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
- Cards have 6 fields: Word, Definition (RU+EN), Example (3 sentences with register tags), Collocations, Synonyms (with nuanced distinctions in Russian), Register + usage notes
- Professional CSS: Georgia serif, monospace examples (familiar to engineers), dark mode support, register color-coded
- Recall card has blurred example hint (hover/tap to reveal) to avoid giving away the answer
- Claude prompt tuned for professional/technical context in examples
- Multi-language support via `--lang` flag: definitions/synonyms in native language (default: ru)
- Prompt templates at `prompts/english/card_prompt_{lang}.txt` — currently `ru` available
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
  # --delay D        Delay between API batches (default: 1.0s)
  # --db DB          Word database path
  # --cache-db DB    Card cache path
  # Examples:
  #   python -m english_anki generate -c awl -n 50 -y
  #   python -m english_anki generate -c phrasal -y

skip WORD... [--reason R] [--db DB]                   # Mark words as skipped

# Deck building
build-deck [--category C] [--deck-name NAME] [--lang LANG] [-o FILE]  # Build APKG from cache
  # --generate-missing   Generate uncached words before building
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
python -m english_anki add albeit --model claude-opus-4-6 --no-review
```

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
