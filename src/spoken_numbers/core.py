"""speak() and explain(): the whole pipeline."""

from __future__ import annotations

import voxnorm

from .identifiers import find_protected, mask, spell, unmask
from .options import Options
from .postpass import postpass
from .prepass import prepass
from .span import Span


def speak(text: str, options: Options | None = None) -> str:
    """Rewrite numbers in English text as words a TTS model reads cleanly."""
    if not any(c.isdigit() for c in text):
        return text  # nothing to speak; style passes never touch digit-free text
    opts = options or Options()
    protected = [(s, e) for s, e, _ in find_protected(text)]
    pre, _ = prepass(text, opts, protected)
    masked, saved = mask(pre)
    spoken = postpass(voxnorm.normalize(masked, lang="en"), opts)
    return unmask(spoken, saved, opts.identifiers)


def explain(text: str, options: Options | None = None) -> list[Span]:
    """The decisions spoken-numbers made, in text order. voxnorm then reads the remaining digits."""
    opts = options or Options()
    found = find_protected(text)
    _, spans = prepass(text, opts, [(s, e) for s, e, _ in found])
    for start, end, kind in found:
        if kind != "identifier":
            continue
        original = text[start:end]
        if opts.identifiers == "leave":
            spans.append(Span(original, start, end, "identifier", original, "protected"))
        else:
            spans.append(Span(original, start, end, "identifier", spell(original), "spelled"))
    return sorted(spans, key=lambda s: s.start)
