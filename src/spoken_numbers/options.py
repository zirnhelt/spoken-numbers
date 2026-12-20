"""Options: every knob that changes how numbers are spoken."""

from __future__ import annotations

from dataclasses import dataclass

_CHOICES = {
    "cents": ("drop_if_rounded", "always", "never"),
    "and_style": ("british", "american"),
    "year_style": ("paired", "cardinal"),
    "identifiers": ("leave", "spell"),
    "locale": ("en-CA", "en-US", "en-GB"),
    "hundreds": ("ranges", "always", "never"),
}


@dataclass(frozen=True)
class Options:
    """How to speak numbers. Defaults are tuned for podcast listening.

    round_above: quantities above this are rounded to ``sig_figs``; None disables.
    hedge: word added when rounding changes a value ("about"), unless the text
        already hedges. None rounds without a hedge.
    cents: "drop_if_rounded", "always" or "never".
    and_style: "british" (two hundred and fifty) or "american" (two hundred fifty).
    negative_word: spoken for a leading minus sign.
    year_style: "paired" (twenty twenty-six) or "cardinal" (left to voxnorm).
    identifiers: "leave" (COP31 as written) or "spell" (C O P thirty-one).
    locale: "en-CA", "en-US" or "en-GB"; decides "per cent" vs "percent".
    hundreds: "always" (1,300 people -> thirteen hundred; range ends up to
        9,900 too: 2,500 to 3,000 -> twenty-five hundred to three thousand),
        "ranges" (only range ends) or "never".
    """

    round_above: int | None = 10_000
    sig_figs: int = 2
    hedge: str | None = "about"
    cents: str = "drop_if_rounded"
    and_style: str = "british"
    negative_word: str = "negative"
    year_style: str = "paired"
    identifiers: str = "leave"
    locale: str = "en-CA"
    hundreds: str = "always"

    def __post_init__(self) -> None:
        for field, allowed in _CHOICES.items():
            if getattr(self, field) not in allowed:
                raise ValueError(f"{field}={getattr(self, field)!r}; expected one of {allowed}")
        if self.sig_figs < 1:
            raise ValueError(f"sig_figs must be >= 1, got {self.sig_figs}")

    @classmethod
    def podcast(cls) -> Options:
        """Defaults: round large quantities with a hedge, British style."""
        return cls()

    @classmethod
    def exact(cls) -> Options:
        """Never round; read every value as written."""
        return cls(round_above=None)
