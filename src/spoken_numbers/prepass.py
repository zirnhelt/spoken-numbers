"""Pre-pass: everything we decide before voxnorm sees the text.

Works in one left-to-right scan so every Span indexes the caller's text.
Rounding stays in digit space ("$176,917.50" -> "about $180,000") and voxnorm
reads the result. Years, decades and fiscal ranges are written out as words,
because voxnorm reads them as plain cardinals ("one thousand nine hundred and
seventy-three") or not at all.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal

from .options import Options
from .span import Span

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_TENS_PLURAL = {1: "tens", 2: "twenties", 3: "thirties", 4: "forties", 5: "fifties",
                6: "sixties", 7: "seventies", 8: "eighties", 9: "nineties"}

_SCALES = {"thousand": Decimal(10) ** 3, "million": Decimal(10) ** 6,
           "billion": Decimal(10) ** 9, "trillion": Decimal(10) ** 12}

# Already approximate: round freely, add no hedge.
_APPROXIMATORS = ("about", "roughly", "around", "approximately", "some")
# A limit: rounding would move it ("up to $175,000" is a cap, not an estimate), so keep it exact.
_BOUNDS = ("up to", "over", "more than", "less than", "under", "nearly", "almost")
# Before a noun phrase ("a $1.6 billion build") the hedge must read as an adverb.
_DETERMINERS = frozenset("a an the this that its their his her our each".split())
_ATTRIBUTIVE_HEDGE = {"about": "roughly"}

# Words that make a 4-digit number a count, not a year ("2000 people").
_COUNT_NOUNS = frozenset(
    "people persons residents homes houses households jobs units beds students members cases "
    "deaths customers workers votes words times hours days km kilometres kilometers metres "
    "meters feet ft miles hectares acres tonnes tons kg kilograms litres liters dollars "
    "calories steps pages seats".split()
)
# Words that make 1100-1899 a year ("since 1215"); 1900-2099 need none.
_YEAR_CUES = frozenset("in since by from until till to of year circa c. around before after".split())

_SCAN = re.compile(
    r"(?P<fiscal>(?<![\w$€£.,/-])(?P<fy1>1[1-9]\d\d|20\d\d)[-–/](?P<fy2>\d{4}|\d{2})(?![\w%]|[.,]\d|[-–/]\d))"
    r"|(?P<decade>(?<![\w$€£.,])(?P<dc>(?:1[1-9]|20)?\d0)s\b)"
    r"|(?P<number>(?<![\w.,:/#])"
    r"(?P<neg>[-−](?=\d))?"
    r"(?P<pre>(?:US|CA|C|AU)?[$€£])?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:(?P<hy>-)|\s)?(?P<scale>(?<=[-\s])(?:thousand|million|billion|trillion)\b)?"
    r"(?![\w]|[-–/]\w|:\d|[.,]\d))"
)


def _words_0_99(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")


def year_words(year: int, and_style: str = "british") -> str:
    """1973 -> nineteen seventy-three; 2005 -> two thousand and five; 1905 -> nineteen oh five."""
    if 2000 <= year <= 2009:
        if year == 2000:
            return "two thousand"
        return "two thousand " + ("and " if and_style == "british" else "") + _ONES[year - 2000]
    high, low = divmod(year, 100)
    if low == 0:
        return f"{_words_0_99(high)} hundred"
    return f"{_words_0_99(high)} " + (f"oh {_ONES[low]}" if low < 10 else _words_0_99(low))


def _decade_words(token: str) -> str:
    """1990s -> nineteen-nineties; 80s -> eighties; 2000s -> two-thousands."""
    n = int(token)
    century, tens = divmod(n, 100) if n >= 100 else (None, n)
    tens //= 10
    if century is None:
        return _TENS_PLURAL[tens] if tens else "hundreds"
    if tens == 0:
        return "two-thousands" if century == 20 else f"{_words_0_99(century)}-hundreds"
    return f"{_words_0_99(century)}-{_TENS_PLURAL[tens]}"


def _prev_words(text: str, end: int, n: int = 2) -> list[str]:
    return [w.strip(".,;:!?\"'()").lower() for w in text[:end].split()[-n:]]


def _next_word(text: str, start: int) -> str:
    m = re.match(r"\s+([A-Za-z.]+)", text[start:])
    return m.group(1).lower().rstrip(".") if m else ""


def _round_sig(value: Decimal, sig: int) -> Decimal:
    exp = value.copy_abs().adjusted() - (sig - 1)
    return value.quantize(Decimal(1).scaleb(exp), rounding=ROUND_HALF_UP)


def _plain(d: Decimal) -> str:
    s = format(d.normalize(), "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def _render_amount(value: Decimal, scale: str | None) -> str:
    """Digits voxnorm reads well: keep the source's scale word, or add one past a million."""
    if scale is None and value.copy_abs() >= _SCALES["million"]:
        scale = max((s for s, v in _SCALES.items() if v <= value.copy_abs() and s != "thousand"),
                    key=lambda s: _SCALES[s])
    if scale:
        return f"{_plain(value / _SCALES[scale])} {scale}"
    return f"{int(value):,}" if value == value.to_integral_value() else _plain(value)


class _Scanner:
    def __init__(self, text: str, opts: Options, protected: Sequence[tuple[int, int]]) -> None:
        self.text, self.opts, self.protected, self.spans = text, opts, protected, []

    def _emit(self, m: re.Match[str], out: str, category: str, rule: str) -> str:
        if out != m.group(0):
            self.spans.append(Span(m.group(0), m.start(), m.end(), category, out, rule))
        return out

    def __call__(self, m: re.Match[str]) -> str:
        if any(m.start() < e and s < m.end() for s, e in self.protected):
            return m.group(0)
        if m.group("fiscal"):
            return self._fiscal(m)
        if m.group("decade"):
            return self._emit(m, _decade_words(m.group("dc")), "decade", "decade-words")
        return self._number(m)

    def _fiscal(self, m: re.Match[str]) -> str:
        y1, raw2 = int(m.group("fy1")), m.group("fy2")
        y2 = (y1 // 100) * 100 + int(raw2) if len(raw2) == 2 else int(raw2)
        if not y1 < y2 <= y1 + 99 or (len(raw2) == 2 and raw2 == "00"):
            return m.group(0)  # not a forward range: leave it
        style = self.opts.and_style
        second = _words_0_99(y2 % 100) if len(raw2) == 2 else year_words(y2, style)
        return self._emit(m, f"{year_words(y1, style)} to {second}", "fiscal", "fiscal-range")

    def _is_year(self, m: re.Match[str]) -> bool:
        num = m.group("num")
        if m.group("neg") or m.group("pre") or m.group("scale") or not re.fullmatch(r"\d{4}", num):
            return False
        y = int(num)
        if not 1100 <= y <= 2099 or _next_word(self.text, m.end()) in _COUNT_NOUNS:
            return False
        return y >= 1900 or bool(_prev_words(self.text, m.start(), 1)) and \
            _prev_words(self.text, m.start(), 1)[0] in _YEAR_CUES

    def _number(self, m: re.Match[str]) -> str:
        text, opts = self.text, self.opts
        after = text[m.end():m.end() + 9].lower()
        if after.startswith(("%", " per cent", " percent")):
            return m.group(0)
        if self._is_year(m):
            if opts.year_style == "cardinal":
                return m.group(0)
            return self._emit(m, year_words(int(m.group("num")), opts.and_style), "year", "year-paired")

        neg = m.group("neg")
        if neg and m.start() > 0 and text[m.start() - 1] not in " \t\n(":
            return m.group(0)
        pre, scale = m.group("pre") or "", m.group("scale")
        value = Decimal(m.group("num").replace(",", "")) * (_SCALES[scale] if scale else 1)

        prev = _prev_words(text, m.start())
        joined = " ".join(prev)
        bounded = any(joined.endswith(h) for h in _BOUNDS)
        approximate = any(joined.endswith(h) or h in prev for h in _APPROXIMATORS)

        out_value, rule = value, ""
        if bounded:
            pass
        elif opts.round_above is not None and value > opts.round_above:
            out_value, rule = _round_sig(value, opts.sig_figs), "round-sig-figs"
        elif pre and opts.cents == "never" and "." in m.group("num"):
            out_value, rule = value.quantize(Decimal(1), rounding=ROUND_HALF_UP), "drop-cents"

        changed = out_value != value
        if changed or (rule and "." in m.group("num")):
            body = pre + _render_amount(out_value, scale)
        else:
            body = pre + m.group("num") + (f" {scale}" if scale else "")
        if neg:
            body = f"{opts.negative_word} {body}"
        hedge = ""
        if changed and opts.hedge:
            if not approximate:
                attributive = bool(prev) and prev[-1] in _DETERMINERS
                hedge = _ATTRIBUTIVE_HEDGE.get(opts.hedge, opts.hedge) if attributive else opts.hedge
        out = f"{hedge} {body}" if hedge else body
        category = "money" if pre else ("negative" if neg and not changed else "number")
        return self._emit(m, out, category, rule or ("negative" if neg else "hyphen-scale"))


def prepass(
    text: str, opts: Options, protected: Sequence[tuple[int, int]] = ()
) -> tuple[str, list[Span]]:
    """Rewrite numbers we own (rounding, hedge, negatives, years, decades, fiscal ranges).

    Matches overlapping a ``protected`` (start, end) range are left as written.
    """
    scanner = _Scanner(text, opts, protected)
    out = _SCAN.sub(scanner, text)
    # "an roughly" -> "a roughly": the article now precedes the hedge, not the number.
    out = re.sub(r"\b([Aa])n (roughly|about|nearly|around|approximately) ", r"\1 \2 ", out)
    return out, scanner.spans
