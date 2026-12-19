# spoken-numbers — design

Date: 2026-12-19 · Status: draft for approval

## Intent

Text-to-speech models stumble on digits: "$176,917.50", "1997-98", "COP31",
"-2". Cariboo Signals (OpenAI `tts-1`) hears this on air roughly every
episode — about 66 numeric tokens per script, ~100 distinct shapes across
the last 30 scripts. The fix is to hand the TTS model words, not digits.

This package is a **style layer on top of [voxnorm](https://pypi.org/project/voxnorm/)**
(Apache-2.0, active, "never guess" philosophy). voxnorm does detection and
verbalization; this package adds what voxnorm lacks and listeners notice:
rounding with an honest hedge, and spoken-style choices. Public, for anyone
with the same problem.

## Goals

- Rounding of large quantities, always hedged when the value changes.
- Style options: British/American "and", "negative"/"minus", year style,
  cents handling, identifier policy.
- Deterministic, offline, zero API cost, fast enough to run per TTS call.
- `explain()` that shows every span: original, category, output, rule.
- Default output tuned for podcast listening; `Options.exact()` for
  verbatim reading.

## Non-goals

- Languages other than English (voxnorm has CJK; we pass them through).
- Phone numbers, maths, chemistry, SSML — left to voxnorm or untouched.
- Transcripts/captions: callers keep digits there; this is TTS input only.

## Anti-goals (failure even if it "works")

- **Changing a fact.** A rounded number without a hedge, or a hedge stacked
  on an existing one ("nearly about"), is a defect.
- **Reading an identifier as a quantity.** "M eighty-seven", "ESP thirty-two
  C three", "Bill C thirty-nine" read as a count are worse than leaving the
  digits alone.
- **Guessing.** When unsure, leave the span exactly as written.

## Approaches considered

1. Contribute rounding/style upstream to voxnorm — best for everyone, but on
   the maintainer's timeline.
2. **Add-on package over voxnorm — chosen.** Fast to ship, ours to control;
   if voxnorm is abandoned we vendor or replace its core behind the same API.
3. Own package from scratch, zero deps — most control, most duplication.

Chosen by the producer 2026-12-19. Upstream PRs remain an option once our
layer proves the features.

## Decisions (producer)

| Decision | Value |
|---|---|
| Hedge on rounding | Always, unless the text already hedges |
| Audience | Anyone: public repo, PyPI, outsider-ready README |
| "and" in numbers | British by default ("two hundred and fifty") |
| Minus sign | "negative" by default |
| Large numbers | Round; precision not needed on air |

## Architecture

```
text ─► pre-pass (ours) ─► voxnorm.normalize ─► post-pass (ours) ─► text
         round + hedge        detect/verbalize     style fixes
         negative sign        (codes= protects     strip stray commas,
         mask identifiers      what we mark)       "and" style, unmask
```

Work happens in **digit space before voxnorm** wherever possible
("$176,917.50" → "about $180,000"), so voxnorm verbalizes clean input and
we rarely rewrite its words. Post-pass edits are limited to inside spans we
know are number phrases.

### Pre-pass rules (in order, most specific first)

1. **Identifiers → masked.** Letters glued to digits (COP31, M87, ESP32-C3,
   FT8, A85, TOI-2535 b), bill numbers (C-39), `#569`, versions (2.0.0),
   `Name-1` (Sentinel-1, Kepler-413b). Masked with a sentinel voxnorm leaves
   alone, restored after. Policy `identifiers="leave"` (default) restores as
   written; `"spell"` restores "C O P thirty-one".
2. **Rounding.** Quantities (plain, money, measurements) above `round_above`
   round to `sig_figs`. Never years, ordinals, times, dates, identifiers,
   percentages. Add `hedge` unless an approximating word sits right before
   the number (about, roughly, around, approximately, some). After a limit
   word (up to, at least, at most, over, above, below, more than, less than,
   fewer than, under, nearly, almost, exceeding, capped at, maximum/minimum
   of, limit of) the value stays exact: rounding would move the limit ("up to
   $175,000" is a cap). Ranges round as a unit with one hedge, or stay exact
   if both ends would round to the same value. *Amended 2026-12-19 during
   build and final review; see ledger rulings.*
3. **Negative sign.** "-2" (sign before a digit, not a range) → `negative_word`.

### Post-pass

- Remove commas inside verbalized numbers ("one thousand, two hundred") —
  a comma is a pause to the TTS model.
- `and_style="american"` removes "and" between number words.
- Unmask identifiers.

## Options

| Option | Default | Notes |
|---|---|---|
| `round_above` | 10_000 | `None` disables rounding |
| `sig_figs` | 2 | $176,917.50 → about $180,000 |
| `hedge` | "about" | always applied when the value changes |
| `cents` | "drop_if_rounded" | "always" / "never" |
| `and_style` | "british" | "american" |
| `negative_word` | "negative" | "minus" |
| `year_style` | "paired" | 2026 → twenty twenty-six; 2005 → two thousand and five |
| `identifiers` | "leave" | "spell" |
| `locale` | "en-CA" | bare `$` = Canadian dollars; "per cent" |

Presets: `Options.podcast()` (defaults), `Options.exact()` (no rounding).

## API

```python
speak(text: str, options: Options | None = None) -> str
explain(text: str, options: Options | None = None) -> list[Span]
# Span: original, start, end, category, output, rule
```

CLI: `spoken-numbers "text"` and `spoken-numbers --explain file.txt`.

## Testing

- **Corpus test:** ~300 real sentences from Cariboo Signals scripts, each
  with expected output, checked in as `tests/corpus.jsonl`.
- Unit tests per rule; property test: `Options.exact()` never changes a
  digit's value; hedge never doubles.
- **Gate before building the layer:** run voxnorm alone over the full
  corpus and record what it gets right and wrong. If it misreads most
  identifiers or money, revisit approach 3 before writing code.

## Packaging

CC0-1.0 (public domain, as chosen at repo creation), Python ≥3.10, src layout, `pyproject.toml`, GitHub Actions for tests
and PyPI trusted publishing on tag. Runtime deps: `voxnorm` (and through it
`num2words`). **Open risk:** num2words pulls `docopt`, sdist-only, which
failed to build in one environment; verify in CI, and if it bites, document
`--no-deps` or ask upstream to drop it.

## Consumer #1: curated-podcast-generator (separate PR, later)

`speak()` on TTS input only, after `pronunciations.json`, in the OpenAI and
Gemini paths. Transcripts, captions and citations keep digits. New
dependency: requires regenerating `requirements-lock.txt`.

## Left to the builder

Sentinel format for masking; exact hedge-detection window; module layout;
CLI argument parsing.
