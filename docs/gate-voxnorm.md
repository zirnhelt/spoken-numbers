# Gate: voxnorm alone over the corpus

Date: 2026-12-19 · voxnorm 0.6.0 · corpus: `tests/corpus.jsonl` (265 real sentences
from Cariboo Signals scripts, 40 distinct identifiers) · raw output:
`docs/gate-voxnorm-raw.md` (regenerate with `python scripts/gate_voxnorm.py`).

## Verdict: GO, with a larger pre-pass

voxnorm does the tedious verbalization well: money with scale words, cents,
comma numbers, decimals, ordinals, clock times, percentages, units, phone
numbers. Every ❌ below is one the pre-pass can prevent by handling the span
before voxnorm sees it, which is what the gate rule requires. Two of them
(years, decades) were not in the original pre-pass and are now.

## By category

| Category | voxnorm | Example | Verdict | Who handles it |
|---|---|---|---|---|
| Money + scale | Right | `$62.3 billion` → sixty-two point three billion dollars | ✅ | voxnorm (rounding is ours) |
| Money, cents | Right | `$55.76` → fifty-five dollars and seventy-six cents | ✅ | voxnorm; `cents` option ours |
| Money, foreign | Right | `US$3.9 million` → three point nine million US dollars | ✅ | voxnorm |
| Money, hyphenated scale | Left as digits | `$31-billion`, `$142-million` | — | **pre-pass**: drop the hyphen |
| Comma numbers | Right, no stray comma | `415,000` → four hundred and fifteen thousand | ✅ | voxnorm |
| Decimals | Right | `4.07` → four point zero seven | ✅ | voxnorm |
| Ordinals / dates | Right except the year | `November 20th, 2026` → November twentieth, two thousand and twenty-six | ⚠️ | voxnorm + **pre-pass years** |
| **Years** | Read as cardinals | `1973` → one thousand nine hundred and seventy-three | ❌ | **pre-pass** (`year_style`) |
| **Decades** | Broken | `1990s` → one thousand nine hundred and ninety s · `1970s and 80s` → … seventy s and eighty s | ❌ | **pre-pass**: nineteen-nineties, eighties |
| Fiscal years | Left as digits (never guess) | `2026-27`, `2026/27`, `2027-28` | — | **pre-pass**: twenty twenty-six twenty-seven |
| Negatives | Left as digits | `-2`, `-6` | — | **pre-pass** (`negative_word`) |
| **Glued identifiers** | Digit by digit | `COP31` → COP three one · `France24` → France two four · `316L` → three hundred and sixteen L | ❌ | **pre-pass mask** (leave as written) |
| Hyphen identifiers | Left as digits | `C-39`, `Sentinel-1`, `WD-40`, `OBD-1` | ✅ | voxnorm already leaves them; mask anyway |
| Versions | Left as digits | `2.0.0` | ✅ | mask anyway |
| Times | Right | `5:30 p.m.` → five thirty p m | ✅ | voxnorm |
| Percent | Right, US spelling | `38%` → thirty-eight percent | ⚠️ | post-pass: "per cent" for `en-CA` |
| Measurements | Right | `21-year-old` → twenty-one-year-old · `500 MHz` → five hundred megahertz | ✅ | voxnorm |
| Phone numbers | Right | `250-398-8220` → two five zero, three nine eight, … | ✅ | voxnorm |
| Long precise amounts | Right but a mouthful | `$1.579 billion` → one point five seven nine billion dollars | ⚠️ | **rounding** → about $1.6 billion |

## Changes to the plan

- Pre-pass gains: years (incl. inside dates), decades, fiscal ranges,
  hyphenated money scale. These are converted to words before voxnorm.
- The post-pass comma strip is dropped: voxnorm already emits number words
  without commas (YAGNI).
- Post-pass gains: `percent` → `per cent` under `locale="en-CA"`.
- British "and" is voxnorm's default (via num2words), so `and_style="british"`
  costs nothing; `"american"` is a post-pass removal.
- docopt built cleanly in a normal venv; the earlier failure was specific to
  `pip install --target`. Packaging risk downgraded.
