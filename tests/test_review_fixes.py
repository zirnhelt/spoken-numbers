"""Regressions from the final whole-branch review. One test per finding."""

import itertools
import re
from decimal import Decimal

import pytest

from spoken_numbers import Options, speak
from spoken_numbers.prepass import prepass


# C1: whitespace after a number survives whatever follows it.
@pytest.mark.parametrize("sep", [" — a record.", " (a record).", "\n\nNext.", " [pause:300]", ' "quoted"'])
@pytest.mark.parametrize("num", ["12,345", "2026", "-2", "$12,345", "42"])
def test_c1_whitespace_after_number_kept(num, sep):
    for opts in (Options(), Options.exact()):
        out = speak(f"It hit {num}{sep}", opts)
        assert out.endswith(sep), out


# C2: negative money keeps its sign as negative_word.
@pytest.mark.parametrize(
    "text,expected",
    [("Net income: -$23,456.", "Net income: about negative twenty-three thousand dollars."),
     ("Net income: -$2,345.", "Net income: negative two thousand three hundred and forty-five dollars."),
     ("-$2.5 million", "negative two point five million dollars")],
)
def test_c2_negative_money(text, expected):
    assert speak(text) == expected


# I1: an approximator only counts when it sits right before the number.
def test_i1_about_as_preposition_still_hedges():
    assert speak("We worried about the 12,345 people affected.") == \
        "We worried about the roughly twelve thousand people affected."


def test_i1_some_as_pronoun_still_hedges():
    assert speak("For some, 12,345 is a lot.") == "For some, about twelve thousand is a lot."


# I2: more limit words keep the value exact.
@pytest.mark.parametrize("bound", ["At least", "at most", "fewer than", "above", "below", "exceeding",
                                   "a maximum of", "a minimum of", "capped at", "a limit of", "no fewer than"])
def test_i2_limit_words_keep_exact(bound):
    assert prepass(f"{bound} 23,456 people", Options())[0] == f"{bound} 23,456 people"


# I3: ranges round together, once, or not at all.
def test_i3_collapsing_range_stays_exact():
    assert prepass("12,345 to 12,355 people", Options())[0] == "12,345 to 12,355 people"


def test_i3_range_hedged_once():
    assert prepass("roughly 15,500 to 16,700", Options())[0] == "roughly 16,000 to 17,000"
    assert prepass("1.5 million to 2.25 million", Options())[0] == "about 1.5 million to 2.3 million"
    assert prepass("$12,345 – $67,891 each", Options())[0] == "about $12,000 – $68,000 each"


# I4: fiscal ranges need a year context.
@pytest.mark.parametrize("text", ["2010-15 units", "1950-60 people", "Regulation (EU) 2019/2088 applies.",
                                  "ISO 9001-2015 audit"])
def test_i4_not_fiscal(text):
    assert prepass(text, Options())[0] == text


def test_i4_cued_slash_range_still_converts():
    assert prepass("in 2027/2028,", Options())[0] == "in twenty twenty-seven to twenty twenty-eight,"


# I5: the article fix touches only hedges we inserted.
@pytest.mark.parametrize("text", ["It was an approximately equal split.", "an about page and an around trip"])
def test_i5_article_fix_is_local(text):
    assert speak(text) == text


def test_i5_article_matches_inserted_hedge():
    assert prepass("an $11.2 billion project", Options())[0] == "a roughly $11 billion project"
    assert prepass("a 12,345 bill", Options(hedge="approximately"))[0] == "an approximately 12,000 bill"


# I6: text with no digits comes back byte-for-byte.
@pytest.mark.parametrize("text,opts", [("About fifty percent agreed.", Options()),
                                       ("one hundred and one dalmatians", Options(and_style="american"))])
def test_i6_digit_free_untouched_by_postpass(text, opts):
    assert speak(text, opts) == text


# I7: N-unit compounds reach the TTS as words, never rounded.
@pytest.mark.parametrize(
    "text,expected",
    [("a 14,000-hectare fire", "a fourteen thousand-hectare fire"),
     ("a 12-volt motor", "a twelve-volt motor"),
     ("a 3.5-million-hectare area", "a three point five-million-hectare area"),
     ("4.6-fold", "four point six-fold")],
)
def test_i7_compounds_spoken(text, expected):
    assert speak(text) == expected


# I8: cents="always" keeps cents even above round_above.
def test_i8_cents_always_keeps_cents():
    assert prepass("$12,345.67 paid", Options(cents="always"))[0] == "$12,345.67 paid"
    assert prepass("$12,345.67 paid", Options())[0] == "about $12,000 paid"


# I9: properties over generated numbers.
SIGNS = ["", "-"]
PREFIXES = ["", "$", "€"]
NUMS = ["7", "42", "12,345", "176,917.50", "8.3", "2,500,000"]
SCALES = ["", " million"]
SEPS = [" ", "\n", "\n\n", " — ", " (", ' "', " [pause:1] ", ".", ", "]
CASES = [f"{s}{p}{n}{sc}" for s, p, n, sc in itertools.product(SIGNS, PREFIXES, NUMS, SCALES)]


def _value(token: str) -> Decimal:
    num = re.search(r"\d[\d,]*(?:\.\d+)?", token).group().replace(",", "")
    return Decimal(num) * (Decimal(10) ** 6 if "million" in token else 1)


@pytest.mark.parametrize("sep", SEPS)
def test_i9_whitespace_and_separators_preserved(sep):
    for case in CASES:
        out = speak(f"x {case}{sep}tail")
        assert out.endswith(f"{sep}tail"), (case, sep, out)


def test_i9_exact_never_changes_a_value():
    for case in CASES:
        out, spans = prepass(f"x {case} y", Options.exact())
        for s in spans:
            assert s.rule in ("negative",), (case, s)
        assert _value(out) == _value(case)


def test_i9_negative_always_spoken():
    for case in CASES:
        if case.startswith("-"):
            assert re.match(r"x (about )?negative ", speak(f"x {case} y")), case


def test_i9_hedge_never_doubles():
    for case in CASES:
        for lead in ("", "about ", "roughly ", "a "):
            once = speak(f"x {lead}{case} y")
            assert not re.search(r"\b(about|roughly) (about|roughly)\b", once), once
            assert speak(once) == once
