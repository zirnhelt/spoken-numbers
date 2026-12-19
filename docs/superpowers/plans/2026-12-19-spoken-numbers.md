# spoken-numbers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A public Python package that rewrites numbers in English text into words a TTS model reads cleanly, adding hedged rounding and spoken-style options on top of voxnorm.

**Architecture:** Three stages per call: an ours-only pre-pass in digit space (mask identifiers, round + hedge, negative sign), `voxnorm.normalize`, then an ours-only post-pass on number phrases (comma strip, "and" style, unmask). `explain()` runs the same pipeline and records a `Span` per change.

**Tech Stack:** Python ≥3.10, voxnorm (→ num2words), pytest, hatchling, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-19-spoken-numbers-design.md`

## Global Constraints

- Licence CC0-1.0; Python ≥3.10; src layout; `pyproject.toml`.
- Runtime dependencies: `voxnorm` only (plus what it pulls). Nothing else.
- Deterministic and offline: no network, no randomness, no clock.
- Defaults: `round_above=10_000`, `sig_figs=2`, `hedge="about"`, `cents="drop_if_rounded"`, `and_style="british"`, `negative_word="negative"`, `year_style="paired"`, `identifiers="leave"`, `locale="en-CA"`.
- Never round years, ordinals, times, dates, identifiers, percentages.
- A rounded value always carries the hedge unless one of: about, nearly, almost, roughly, around, approximately, up to, over, more than, less than, under, some — sits within the 2 preceding words.
- When unsure, leave the span exactly as written.

## Review Focus

1. **Bracketed stage tags** (`[pause:1200]`, `[laughs]`) must pass through untouched — podcast scripts carry them; voxnorm only protects `<...>` markup. Test in Task 5.
2. **Hyphen ambiguity:** `-2` (negative), `1997-98` (range), `C-39` (identifier), `93-year-old` (compound) — each read its own way, and an en dash `1997–98` behaves like the hyphen. Tests in Tasks 3 and 4.
3. **Sentence-final punctuation** next to a number (`in 2026.`, `$8.3 million,`) must survive with the punctuation in place. Test in Task 5.
4. **Idempotence:** `speak(speak(x)) == speak(x)`; the hedge never stacks on re-run. Test in Task 5.
5. **Text with no digits** returns byte-for-byte identical, including non-English text. Test in Task 5.

---

### Task 1: Scaffold, corpus, and the voxnorm gate

Decision point. The output is a written verdict, not library code.

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/spoken_numbers/__init__.py` (version only)
- Create: `scripts/build_corpus.py`, `scripts/gate_voxnorm.py`
- Create: `tests/corpus.jsonl`, `docs/gate-voxnorm.md`

**Interfaces:**
- Produces: `tests/corpus.jsonl`, one JSON object per line: `{"id": str, "text": str, "categories": [str], "source": str}`. Category names: `integer, year, ordinal, comma_number, money, decimal, percent, identifier, range, measurement, time, negative, decade`. Task 5 adds `"expected"` to each line.

- [ ] **Step 1:** `pyproject.toml` with hatchling, name `spoken-numbers`, `requires-python = ">=3.10"`, `dependencies = ["voxnorm>=0.6"]`, dev extra `pytest`. Venv in `.venv` (gitignored).
- [ ] **Step 2:** `scripts/build_corpus.py --scripts DIR --out tests/corpus.jsonl --per-category 25`: read `**RILEY:**`/`**CASEY:**` lines from the podcast scripts, strip `[...]` tags, split into sentences, keep sentences with a digit, label categories by regex, take up to 25 per category (stable order by date, then position), ~300 total.
- [ ] **Step 3:** `scripts/gate_voxnorm.py`: run `voxnorm.normalize(text, lang="en")` on every corpus line. Write `docs/gate-voxnorm.md` with one table per category (input, voxnorm output, verdict: ✅ right · ⚠️ readable but off-style · ❌ wrong reading · — left as digits).
- [ ] **Step 4:** Grade each row by hand. Summarize per category.
- [ ] **Step 5: Decide.** Go if identifiers and money have **no ❌** that the pre-pass mask or rounding can't prevent. Otherwise stop and return to the producer with approach 3.
- [ ] **Step 6:** Commit scaffold, scripts, corpus and report.

### Task 2: Options

**Files:** Create `src/spoken_numbers/options.py`; Test `tests/test_options.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class Options` with the fields and defaults from Global Constraints. `Options.podcast() -> Options` (defaults), `Options.exact() -> Options` (`round_above=None`). Invalid enum values raise `ValueError` in `__post_init__`.

- [ ] Test: `Options() == Options.podcast()`; `Options.exact().round_above is None`; `Options(and_style="welsh")` raises `ValueError`.
- [ ] Implement; run tests; commit.

### Task 3: Identifier masking

**Files:** Create `src/spoken_numbers/identifiers.py`; Test `tests/test_identifiers.py`

**Interfaces:**
- Produces: `mask(text: str) -> tuple[str, list[str]]`, which swaps each identifier for a sentinel voxnorm passes through untouched (format chosen after Task 1 shows what survives). `unmask(text: str, saved: list[str], policy: str) -> str`, where `"leave"` restores verbatim and `"spell"` spells letters and reads digit runs as a number ("COP31" → "C O P thirty-one").

- [ ] Test, parametrized, must mask: `COP31, M87, ESP32-C3, FT8, A85, TOI-2535 b, C-39, #569, 2.0.0, Sentinel-1, Kepler-413b, 3D`. Must not mask: `2026, 415,000, $8.3, 93-year-old, 1997-98, -2, 20th, 5:30`.
- [ ] Test: `unmask(*mask(s), "leave") == s` for every corpus line.
- [ ] Implement; run tests; commit.

### Task 4: Pre-pass — rounding, hedge, negative, years, decades, fiscal ranges

**Files:** Create `src/spoken_numbers/prepass.py`; Test `tests/test_prepass.py`

**Interfaces:**
- Consumes: `Options`.
- Produces: `prepass(text: str, opts: Options) -> tuple[str, list[Span]]`. `Span` lives in `src/spoken_numbers/span.py` as `@dataclass(frozen=True) class Span: original: str; start: int; end: int; category: str; output: str; rule: str`.

- [ ] Tests (defaults):
  - `"$176,917.50 for a pump"` → `"about $180,000 for a pump"`
  - `"Nearly 415,000 customers"` → `"Nearly 420,000 customers"` (hedge present, not doubled)
  - `"2.5 million people"` → unchanged (2 sig figs already)
  - `"$8.3 million"` → unchanged; `"$192 million"` → `"about $190 million"`
  - `"€112 billion"` → `"about €110 billion"`
  - `"38 per cent"`, `"5:30 p.m."`, `"November 20th"` → unchanged
  - `"a low of -2"` → `"a low of negative 2"`
  - Years (gate: voxnorm reads them as cardinals): `"in 1973."` → `"in nineteen seventy-three."`; `"November 20th, 2026,"` → `"November 20th, twenty twenty-six,"`; `"2005"` → `"two thousand and five"`; `"1905"` → `"nineteen oh five"`; `year_style="cardinal"` leaves years to voxnorm. A year is 1100–2099 standing alone, not followed by a unit, scale word or `%`, and not part of a comma number.
  - Decades: `"the 1990s"` → `"the nineteen-nineties"`; `"the 1970s and 80s"` → `"the nineteen-seventies and eighties"`; `"the mid-2030s"` → `"the mid-twenty-thirties"`
  - Fiscal ranges: `"2026-27"`, `"2026/27"`, `"2026–27"` → `"twenty twenty-six to twenty-seven"`; `"1997-98"` → `"nineteen ninety-seven to ninety-eight"`; `"2027/2028"` → `"twenty twenty-seven to twenty twenty-eight"`
  - Hyphenated scale: `"$31-billion bid"` → `"$31 billion bid"` (then rounding applies as usual)
  - `Options.exact()`: `"$176,917.50"` unchanged
  - `cents="always"`: `"$4.25"` unchanged; `"$9,999.99"` (below threshold) unchanged
- [ ] Implement: round half up to `sig_figs`; reformat with thousands commas so voxnorm reads it; keep the scale word (million/billion) and the currency prefix (`$`, `US$`, `€`, `£`) attached. Years, decades and fiscal ranges are written out as words here (voxnorm leaves words alone).
- [ ] Run tests; commit.

### Task 5: Pipeline, post-pass, `speak` / `explain`, corpus expectations

**Files:** Create `src/spoken_numbers/postpass.py`, `src/spoken_numbers/core.py`; Modify `src/spoken_numbers/__init__.py`; Test `tests/test_core.py`, `tests/test_corpus.py`; Modify `tests/corpus.jsonl`

**Interfaces:**
- Consumes: `mask`, `unmask`, `prepass`, `Options`, `Span`.
- Produces: `speak(text: str, options: Options | None = None) -> str` and `explain(text: str, options: Options | None = None) -> list[Span]`, exported from `spoken_numbers` along with `Options` and `Span`.

- [ ] Post-pass tests (gate: voxnorm emits no commas inside number words, so there is no comma strip): `and_style="american"` turns voxnorm's `"four hundred and fifteen thousand"` into `"four hundred fifteen thousand"`; plain prose `"bread and butter"` and the list `"one, two and three"` are untouched. `locale="en-CA"` turns voxnorm's `"thirty-eight percent"` into `"thirty-eight per cent"`; `locale="en-US"` leaves it.
- [ ] Review Focus tests: `[pause:1200]` untouched; `"in 2026."` keeps its period; `speak(speak(x)) == speak(x)` over the corpus; a digit-free string and `"会議は始まる"` are returned identical.
- [ ] Generate `"expected"` for each corpus line from the current `speak`, then hand-review every line against the spec and fix the code or the expectation. `test_corpus.py` asserts all lines.
- [ ] `cents` option (pre-pass): `"drop_if_rounded"` is covered by Task 4. `"never"` rounds every amount to the whole unit, hedged when it changes: `"$39.90"` → `"about $40"`, `"$39.00"` → `"$39"`. `"always"` leaves every amount below `round_above` to voxnorm with its cents.
- [ ] Run the full suite; commit.

### Task 6: CLI, README, CI, release

**Files:** Create `src/spoken_numbers/cli.py`, `.github/workflows/tests.yml`, `.github/workflows/release.yml`; Modify `pyproject.toml`, `README.md`

**Interfaces:**
- Produces: console script `spoken-numbers` taking `TEXT` or `--file PATH`, plus `--explain` (tab-separated span table) and `--exact`.

- [ ] Test (`tests/test_cli.py`): `main(["$176,917.50"])` prints the `speak` output; `--explain` prints one row per span.
- [ ] `tests.yml`: Python 3.10–3.13 matrix, `pip install -e .[dev]`, `pytest`. This step confirms whether docopt builds; if it fails, record the workaround in the README.
- [ ] `release.yml`: on tag `v*`, build and publish with PyPI trusted publishing. The producer configures PyPI; the workflow carries no token.
- [ ] README for outsiders: the problem, a before/after example, the options table, the "never guess" rule, credit to voxnorm.
- [ ] Commit; push the branch.

Podcast integration is a separate plan in `curated-podcast-generator`, written after v0.1.0 is tagged.
