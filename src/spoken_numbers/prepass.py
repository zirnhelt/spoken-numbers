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

import voxnorm

from .options import Options
from .span import Span

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_TENS_PLURAL = {1: "tens", 2: "twenties", 3: "thirties", 4: "forties", 5: "fifties",
                6: "sixties", 7: "seventies", 8: "eighties", 9: "nineties"}

_SCALES = {"thousand": Decimal(10) ** 3, "million": Decimal(10) ** 6,
           "billion": Decimal(10) ** 9, "trillion": Decimal(10) ** 12}

# Already approximate when it sits right before the number: round freely, add no hedge.
_APPROXIMATORS = frozenset(("about", "roughly", "around", "approximately", "some"))
# A limit: rounding would move it ("up to $175,000" is a cap, not an estimate), so keep it exact.
_BOUNDS = ("up to", "over", "more than", "less than", "under", "nearly", "almost", "at least",
           "at most", "fewer than", "no fewer than", "no more than", "not more than",
           "not less than", "above", "below", "exceeding", "maximum of", "minimum of",
           "capped at", "limit of")
# Before a noun phrase ("a $1.6 billion build") the hedge must read as an adverb.
_DETERMINERS = frozenset("a an the this that its their his her our each".split())
_ATTRIBUTIVE_HEDGE = {"about": "roughly"}
# Marks a hedge we inserted, so the article fix touches nothing else.
_HEDGE_MARK = "\x00"

# Words that make a 4-digit number a count, not a year ("2000 people").
_COUNT_NOUNS = frozenset(
    "people persons residents homes houses households jobs units beds students members cases "
    "deaths customers workers votes words times hours days km kilometres kilometers metres "
    "meters feet ft miles hectares acres tonnes tons kg kilograms litres liters dollars "
    "calories steps pages seats".split()
)
# Words that make 1100-1899 a year ("since 1215"); 1900-2099 need none.
_YEAR_CUES = frozenset("in since by from until till to of year circa c. around before after".split())

_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_NOT_AFTER = r"(?<![\w.,:/#])(?<!\w[-–])"
_SCAN = re.compile(
    r"(?P<fiscal>(?<![\w$€£.,/-])(?P<fy1>1[1-9]\d\d|20\d\d)(?P<fsep>[-–/])(?P<fy2>\d{4}|\d{2})"
    r"(?![\w%]|[.,]\d|[-–/]\d))"
    r"|(?P<decade>(?<![\w$€£.,])(?P<dc>(?:1[1-9]|20)?\d0)s\b)"
    rf"|(?P<compound>{_NOT_AFTER}(?P<cnum>{_NUM})(?=-[a-z]))"
    rf"|(?P<number>{_NOT_AFTER}"
    r"(?P<neg>[-−](?=(?:US|CA|C|AU)?[$€£]?\d))?"
    r"(?P<pre>(?:US|CA|C|AU)?[$€£])?"
    rf"(?P<num>{_NUM})"
    r"(?:(?:(?P<hy>-)|\s)(?P<scale>thousand|million|billion|trillion)\b)?"
    r"(?![\w]|[-–/]\w|:\d|[.,]\d))"
)
# Joins the two ends of a range: "15,500 to 16,700", "$12,345 – $67,891".
_RANGE_JOIN = re.compile(r"\s+(?:to|–|—|-)\s+")
# "between 1,100 and 1,300": a range for hundreds-style, not for rounding.
_BETWEEN_JOIN = re.compile(r"\s+and\s+")
_FISCAL_SLASH_CUES = frozenset("in from for the fiscal year by until to of during".split())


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


def _hundreds_words(value: Decimal) -> str | None:
    """1300 -> thirteen hundred; None unless 1,100-9,900 and not a whole thousand."""
    if value != value.to_integral_value() or not 1100 <= value <= 9900:
        return None
    n = int(value)
    return None if n % 100 or n % 1000 == 0 else f"{_words_0_99(n // 100)} hundred"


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


def _lead_words(text: str, end: int) -> str:
    """Up to three lower-cased words right before ``end``; empty if punctuation intervenes."""
    m = re.search(r"((?:[A-Za-z]+\s+){0,2}[A-Za-z]+)\s+$", text[:end])
    return m.group(1).lower() if m else ""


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
        # Second ends of ranges already decided by their first end: start -> (value or None, ...).
        self.range_plan: dict[int, Decimal | None] = {}
        # Starts of second range ends, for hundreds-style ("eleven hundred to thirteen hundred").
        self.range_ends: set[int] = set()

    def _emit(self, m: re.Match[str], out: str, category: str, rule: str) -> str:
        clean = out.replace(_HEDGE_MARK, "")
        if clean != m.group(0):
            self.spans.append(Span(m.group(0), m.start(), m.end(), category, clean, rule))
        return out

    def _protected(self, start: int, end: int) -> bool:
        return any(start < e and s < end for s, e in self.protected)

    def __call__(self, m: re.Match[str]) -> str:
        if self._protected(m.start(), m.end()):
            return m.group(0)
        if m.group("fiscal"):
            return self._fiscal(m)
        if m.group("decade"):
            return self._emit(m, _decade_words(m.group("dc")), "decade", "decade-words")
        if m.group("compound"):
            # "14,000-hectare": spoken in full, never rounded ("a about 14,000-hectare" breaks it).
            return self._emit(m, voxnorm.normalize(m.group("cnum"), lang="en"), "compound", "compound-words")
        return self._number(m)

    def _fiscal(self, m: re.Match[str]) -> str:
        y1, raw2 = int(m.group("fy1")), m.group("fy2")
        y2 = (y1 // 100) * 100 + int(raw2) if len(raw2) == 2 else int(raw2)
        if not y1 < y2 <= y1 + 99 or (len(raw2) == 2 and raw2 == "00"):
            return m.group(0)  # not a forward range: leave it
        if _next_word(self.text, m.end()) in _COUNT_NOUNS:
            return m.group(0)  # "2010-15 units" is a count range
        prev = _prev_words(self.text, m.start(), 1)
        if m.group("fsep") == "/" and len(raw2) == 4 and not (prev and prev[0] in _FISCAL_SLASH_CUES):
            return m.group(0)  # "Regulation (EU) 2019/2088" is a document number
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
        prev = _prev_words(self.text, m.start(), 1)
        return y >= 1900 or bool(prev) and prev[0] in _YEAR_CUES

    @staticmethod
    def _value(m: re.Match[str]) -> Decimal:
        scale = m.group("scale")
        return Decimal(m.group("num").replace(",", "")) * (_SCALES[scale] if scale else 1)

    def _target(self, m: re.Match[str], value: Decimal) -> tuple[Decimal, str]:
        """The value to speak and the rule that chose it, ignoring context words."""
        opts, pre, num = self.opts, m.group("pre"), m.group("num")
        if pre and "." in num and opts.cents == "always":
            return value, ""
        if opts.round_above is not None and value > opts.round_above:
            return _round_sig(value, opts.sig_figs), "round-sig-figs"
        if pre and "." in num and opts.cents == "never":
            return value.quantize(Decimal(1), rounding=ROUND_HALF_UP), "drop-cents"
        return value, ""

    def _range_partner(self, m: re.Match[str], between: bool = False) -> re.Match[str] | None:
        join = _RANGE_JOIN.match(self.text, m.end())
        if not join and between and _prev_words(self.text, m.start(), 1) == ["between"]:
            join = _BETWEEN_JOIN.match(self.text, m.end())
        if not join:
            return None
        m2 = _SCAN.match(self.text, join.end())
        if not m2 or not m2.group("number") or self._protected(m2.start(), m2.end()):
            return None
        if bool(m2.group("pre")) != bool(m.group("pre")) or self._is_year(m2):
            return None
        return m2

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
        if neg and m.start() > 0 and text[m.start() - 1] not in " \t\n(\"'":
            return m.group(0)
        pre, scale, num = m.group("pre") or "", m.group("scale"), m.group("num")
        value = self._value(m)

        lead = _lead_words(text, m.start())
        bounded = any(lead == b or lead.endswith(" " + b) for b in _BOUNDS)
        approximate = lead.split()[-1] in _APPROXIMATORS if lead else False

        hedge_allowed = True
        if m.start() in self.range_plan:  # second end of a range: decided with the first
            planned = self.range_plan.pop(m.start())
            out_value, rule = (value, "") if planned is None else (planned, "range")
            hedge_allowed = False
        elif bounded:
            out_value, rule = value, ""
        else:
            out_value, rule = self._target(m, value)
            partner = self._range_partner(m, between=True)
            if partner is not None:
                value2 = self._value(partner)
                out2, _ = self._target(partner, value2)
                if (out_value != value or out2 != value2) and out_value == out2:
                    out_value, rule = value, ""  # rounding would collapse the range
                    self.range_plan[partner.start()] = None
                else:
                    self.range_plan[partner.start()] = out2
                    if out2 != value2 and out_value == value:
                        rule = "range"  # hedge the range once, on its first end

        changed = out_value != value
        if not (changed or pre or neg or scale) and opts.hundreds != "never":
            in_range = m.start() in self.range_ends
            if not in_range:
                partner = self._range_partner(m, between=True)
                if partner is not None:
                    self.range_ends.add(partner.start())
                    in_range = True
            # Alone, only 1,100-1,900 sound natural ("fifteen hundred", not "eighty-six hundred").
            alone = opts.hundreds == "always" and value < 2000
            words = _hundreds_words(value) if in_range or alone else None
            if words:
                return self._emit(m, words, "number", "hundreds")
        if changed or (rule and "." in num):
            body = pre + _render_amount(out_value, scale)
        else:
            body = pre + num + (f" {scale}" if scale else "")
        if neg:
            body = f"{opts.negative_word} {body}"
        hedge = ""
        if (changed or rule == "range") and hedge_allowed and opts.hedge and not approximate:
            prev = _prev_words(text, m.start(), 1)
            attributive = bool(prev) and prev[0] in _DETERMINERS
            hedge = _ATTRIBUTIVE_HEDGE.get(opts.hedge, opts.hedge) if attributive else opts.hedge
        out = f"{_HEDGE_MARK}{hedge} {body}" if hedge else body
        category = "money" if pre else ("negative" if neg and not changed else "number")
        return self._emit(m, out, category, rule or ("negative" if neg else "hyphen-scale"))


def _fix_article(m: re.Match[str]) -> str:
    article = "an" if m.group(2)[0].lower() in "aeiou" else "a"
    return (article.capitalize() if m.group(1)[0].isupper() else article) + " " + m.group(2)


def prepass(
    text: str, opts: Options, protected: Sequence[tuple[int, int]] = ()
) -> tuple[str, list[Span]]:
    """Rewrite numbers we own (rounding, hedge, negatives, years, decades, fiscal ranges).

    Matches overlapping a ``protected`` (start, end) range are left as written.
    """
    scanner = _Scanner(text, opts, protected)
    out = _SCAN.sub(scanner, text)
    # The article now precedes our hedge, not the number: "an $11 billion" -> "a roughly $11 billion".
    out = re.sub(rf"\b([Aa]n?) {_HEDGE_MARK}(\w+)", _fix_article, out)
    return out.replace(_HEDGE_MARK, ""), scanner.spans
