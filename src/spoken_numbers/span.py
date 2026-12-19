"""Span: one change the pipeline made, for explain()."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    """A rewritten piece of text. start/end index the text passed to speak()."""

    original: str
    start: int
    end: int
    category: str
    output: str
    rule: str
