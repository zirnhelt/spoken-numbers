# spoken-numbers
Numbers are hard. Speaking them shouldn’t be.

Text-to-speech models stumble on digits. They read `1973` as "one thousand nine
hundred and seventy-three", `COP31` as "COP three one", and leave `2026-27`
and `-2` for the voice to guess at. `spoken-numbers` rewrites numbers in
English text into words before the text reaches the TTS model, and adds the
two things a listener notices most: **rounding that stays honest** and
**spoken-style choices**.

It is a thin layer over [voxnorm](https://pypi.org/project/voxnorm/), which
does most of the verbalization (money, cents, decimals, times, units, phone
numbers). This package decides what voxnorm should not: years, decades,
fiscal ranges, negatives, identifiers, and how far to round.

```sh
pip install spoken-numbers
```

```python
>>> from spoken_numbers import speak
>>> speak("The $1.579 billion build opens in 2027, after the 1990s plan stalled.")
'The roughly one point six billion dollars build opens in twenty twenty-seven, after the nineteen-nineties plan stalled.'
>>> speak("COP31 ended at 5:30 p.m.; a low of -2 is forecast.")
'COP31 ended at five thirty p m; a low of negative two is forecast.'
>>> speak("Up to $175,000 is available in the 2026-27 budget.")
'Up to one hundred and seventy-five thousand dollars is available in the twenty twenty-six to twenty-seven budget.'
```

Compare voxnorm alone on the first line: "…opens in two thousand and
twenty-seven, after the one thousand nine hundred and ninety s plan stalled."

## Rules it keeps

- **Never guess.** A number whose reading isn't settled by its shape is left as
  written. A voice reading digits is where you started; a wrong reading is worse.
- **Identifiers are not quantities.** `COP31`, `ESP32-C3`, `Bill C-39`, `#569`,
  `2.0.0` and `WD-40` are left exactly as written (or spelled out, if you ask).
  Glued units like `16GB` and `500ms` are not identifiers; voxnorm reads them.
- **Rounding never changes a fact.**
  - Quantities above `round_above` round to `sig_figs` significant figures and
    gain a hedge: `$176,917.50` → "about $180,000".
  - If the word right before the number already approximates ("about",
    "roughly", "around", "approximately", "some"), no second hedge is added.
  - After a limit ("up to", "at least", "at most", "under", "over", "above",
    "below", "more than", "less than", "fewer than", "nearly", "almost",
    "exceeding", "capped at", "maximum of", …) the value stays exact. "Up to
    $175,000" is a cap, and "up to $180,000" would be a different cap.
  - A range rounds as a unit with one hedge ("about 16,000 to 17,000"), or
    stays exact if rounding would make both ends equal.
  - Years, ordinals, times, dates, identifiers and percentages are never rounded.
- **Compounds are spoken, not rounded.** "a 14,000-hectare fire" → "a fourteen
  thousand-hectare fire".
- **Stage directions pass through.** `[pause:1200]` and `[laughs]` are left alone.
- **Text with no digits comes back untouched**, byte for byte.

## Options

```python
from spoken_numbers import Options, speak

speak(text, Options(and_style="american", locale="en-US", negative_word="minus"))
speak(text, Options.exact())     # never round
```

| Option | Default | Choices / effect |
|---|---|---|
| `round_above` | `10_000` | Round quantities above this. `None` disables rounding. |
| `sig_figs` | `2` | Significant figures kept when rounding. |
| `hedge` | `"about"` | Added when rounding changes a value. Before a noun phrase it becomes "roughly" ("a roughly $1.6 billion build"). `None` rounds without one. |
| `cents` | `"drop_if_rounded"` | Cents go when an amount is rounded. `"always"` never rounds an amount that has cents; `"never"` rounds every amount to the whole unit. |
| `and_style` | `"british"` | "two hundred and fifty", or `"american"`: "two hundred fifty". |
| `negative_word` | `"negative"` | Spoken for a leading minus: "negative two" or `"minus"`. |
| `year_style` | `"paired"` | "twenty twenty-six", "nineteen oh five", "two thousand and five"; `"cardinal"` leaves years to voxnorm. |
| `identifiers` | `"leave"` | `"spell"`: COP31 → "C O P thirty-one". |
| `locale` | `"en-CA"` | `"en-CA"` and `"en-GB"` say "per cent"; `"en-US"` says "percent". |
| `hundreds` | `"always"` | Counts from 1,100 to 1,900 in hundreds: "1,300 people" → "thirteen hundred people". Range ends go up to 9,900: "2,500 to 3,000" → "twenty-five hundred to three thousand". `"ranges"` does it only for range ends; `"never"` says "one thousand three hundred". Whole thousands and money stay as they are. |

## Seeing why

`explain()` lists the decisions spoken-numbers made, with positions in your text:

```python
>>> from spoken_numbers import explain
>>> for s in explain("COP31 in 1973 cost $192 million"):
...     print(s.category, s.original, "→", s.output)
identifier COP31 → COP31
year 1973 → nineteen seventy-three
money $192 million → about $190 million
```

voxnorm then reads whatever digits remain. From the shell:

```sh
spoken-numbers "In 2026, COP31 cost \$192 million."
spoken-numbers --file script.txt
spoken-numbers --explain "COP31 in 1973 cost \$192 million"
```

## What it doesn't do

English only (voxnorm also speaks Chinese, Japanese and Korean; call it
directly for those). Shapes whose reading isn't settled are left as digits:
scores and ties (`45-45`), bare ranges (`10-20`), slash dates (`12/19/2026`)
and document numbers (`Regulation (EU) 2019/2088`). No phone-number, maths, chemistry or SSML handling beyond
what voxnorm does. It rewrites TTS input. Keep the digits in your transcripts
and captions.

## How it's tested

`tests/corpus.jsonl` holds 265 real sentences from a daily news podcast, each
with its hand-reviewed spoken form, and runs on every push.
`docs/gate-voxnorm.md` records what voxnorm gets right and wrong on its own,
which is why this layer exists.

## Credits and licence

Built on [voxnorm](https://github.com/allen2c/voxnorm) (Apache-2.0), which
uses [num2words](https://pypi.org/project/num2words/) (LGPL). This package is
released into the public domain under CC0-1.0.
