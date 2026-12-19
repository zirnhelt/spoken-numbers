"""Hide identifiers (COP31, ESP32-C3, C-39, 2.0.0) so nothing reads them as quantities."""

from __future__ import annotations

import re

import voxnorm

# Suffixes glued to a number that make it a unit, ordinal or decade, not an identifier.
# voxnorm reads units itself ("500ms" -> five hundred milliseconds).
_NOT_ID_SUFFIX = frozenset(
    "st nd rd th s k K M B bn x p km kg g mg m cm mm ms min h hr hrs sec "
    "GB MB KB TB kB Gb Mb Hz kHz MHz GHz W kW kWh MW MWh GW V mV A mA mAh "
    "mph kph kmh fps ft in lb lbs oz ha".split()
)

_SEG = r"(?:-[A-Za-z0-9]+)*"
_IDENTIFIER = re.compile(
    r"(?<![\w$€£.])(?:"
    r"\d+(?:\.\d+){2,}"                       # version: 2.0.0
    r"|#\d+"                                  # number sign: #569
    rf"|[A-Z][A-Za-z]*-?\d[A-Za-z0-9]*{_SEG}" # COP31, C-39, ESP32-C3, Sentinel-1
    rf"|[a-z]+\d[A-Za-z0-9]*{_SEG}"           # s5i, simon42
    rf"|(?P<lead>\d+)(?P<suf>[A-Za-z][A-Za-z0-9]*){_SEG}"  # 3D, 316L, 28BYJ-48
    r")(?![\w])"
)

# Placeholder made only of letters, so voxnorm passes it through untouched.
_SENTINEL = "xqzid{}xqz"
_SENTINEL_RE = re.compile(r"xqzid([a-j]+)xqz")


def _encode(n: int) -> str:
    return "".join("abcdefghij"[int(d)] for d in str(n))


def _decode(s: str) -> int:
    return int("".join(str("abcdefghij".index(c)) for c in s))


def mask(text: str) -> tuple[str, list[str]]:
    """Replace each identifier with a letters-only placeholder; return text and originals."""
    saved: list[str] = []

    def repl(m: re.Match[str]) -> str:
        if m.group("suf") is not None and m.group("suf") in _NOT_ID_SUFFIX:
            return m.group(0)
        saved.append(m.group(0))
        return _SENTINEL.format(_encode(len(saved) - 1))

    return _IDENTIFIER.sub(repl, text), saved


def _spell(identifier: str) -> str:
    """COP31 -> 'C O P thirty-one'; letters spelled, digit runs read as numbers."""
    parts: list[str] = []
    for token in re.findall(r"[A-Za-z]|\d+|[#.]", identifier):
        if token == "#":
            parts.append("number")
        elif token == ".":
            parts.append("point")
        elif token.isdigit():
            parts.append(token)
        else:
            parts.append(token.upper())
    return voxnorm.normalize(" ".join(parts), lang="en")


def unmask(text: str, saved: list[str], policy: str) -> str:
    """Put identifiers back: verbatim ("leave") or spelled out ("spell")."""
    render = (lambda s: s) if policy == "leave" else _spell
    return _SENTINEL_RE.sub(lambda m: render(saved[_decode(m.group(1))]), text)
