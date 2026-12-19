"""Post-pass: style fixes on voxnorm's number words."""

from __future__ import annotations

import re

from .options import Options

_NUMBER_WORD = (r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
                r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|"
                r"sixty|seventy|eighty|ninety)(?:-\w+)?")
_SCALE_WORD = r"(?:hundred|thousand|million|billion|trillion)"

# "four hundred and fifteen" -> "four hundred fifteen": only between a scale word and a number word.
_BRITISH_AND = re.compile(rf"\b({_SCALE_WORD}) and (?={_NUMBER_WORD}\b)")
_PERCENT = re.compile(rf"\b({_NUMBER_WORD}|{_SCALE_WORD}) percent\b")


def postpass(text: str, opts: Options) -> str:
    """Apply and_style and locale to voxnorm's output."""
    if opts.and_style == "american":
        text = _BRITISH_AND.sub(r"\1 ", text)
    if opts.locale in ("en-CA", "en-GB"):
        text = _PERCENT.sub(r"\1 per cent", text)
    return text
