import pytest

from spoken_numbers.options import Options
from spoken_numbers.prepass import prepass

D = Options()


def pp(text, opts=D):
    return prepass(text, opts)[0]


@pytest.mark.parametrize(
    "text,expected",
    [
        # rounding + hedge
        ("$176,917.50 for a pump", "about $180,000 for a pump"),
        ("Nearly 415,000 customers", "Nearly 415,000 customers"),
        ("up to $175,000 for", "up to $175,000 for"),
        ("more than 105,000 people", "more than 105,000 people"),
        ("under 27,500 left", "under 27,500 left"),
        ("about 141 million bushels", "about 140 million bushels"),
        ("some 27,500 trees", "some 28,000 trees"),
        ("2.5 million people", "2.5 million people"),
        ("$8.3 million", "$8.3 million"),
        ("$192 million", "about $190 million"),
        ("€112 billion", "about €110 billion"),
        ("a $1.579 billion build", "a roughly $1.6 billion build"),
        ("worth $7,180,000, plus", "worth about $7.2 million, plus"),
        ("up to $247,838.10 each", "up to $247,838.10 each"),
        ("$50,000 at the start", "$50,000 at the start"),
        ("a 14,000-hectare farm", "a fourteen thousand-hectare farm"),
        # left alone
        ("38 per cent", "38 per cent"),
        ("up 38% this year", "up 38% this year"),
        ("5:30 p.m.", "5:30 p.m."),
        ("November 20th", "November 20th"),
        ("a 93-year-old resident", "a ninety-three-year-old resident"),
        ("call 250-398-8220 now", "call 250-398-8220 now"),
        # negative
        ("a low of -2 today", "a low of negative 2 today"),
        ("a low of −6.", "a low of negative 6."),
        # years
        ("in 1973.", "in nineteen seventy-three."),
        ("November 20th, 2026, and", "November 20th, twenty twenty-six, and"),
        ("in 2005", "in two thousand and five"),
        ("in 1905", "in nineteen oh five"),
        ("in 1900", "in nineteen hundred"),
        ("in 2000", "in two thousand"),
        ("2000 people came", "2000 people came"),
        ("since 1215,", "since twelve fifteen,"),
        ("about 1500 metres", "about fifteen hundred metres"),
        # decades
        ("the 1990s.", "the nineteen-nineties."),
        ("the 1970s and 80s.", "the nineteen-seventies and eighties."),
        ("the mid-2030s", "the mid-twenty-thirties"),
        ("in the 2000s", "in the two-thousands"),
        ("keep under-16s off", "keep under-16s off"),
        # fiscal ranges
        ("the 2026-27 budget", "the twenty twenty-six to twenty-seven budget"),
        ("the 2026/27 budget", "the twenty twenty-six to twenty-seven budget"),
        ("the 2026–27 budget", "the twenty twenty-six to twenty-seven budget"),
        ("the 1997-98 event", "the nineteen ninety-seven to ninety-eight event"),
        ("in 2027/2028,", "in twenty twenty-seven to twenty twenty-eight,"),
        ("a 45-45 tie", "a 45-45 tie"),
        # hyphenated scale
        ("the $31-billion bid", "the $31 billion bid"),
        ("the $142-million plan", "the roughly $140 million plan"),
    ],
)
def test_defaults(text, expected):
    assert pp(text) == expected


def test_exact_never_rounds():
    assert pp("$176,917.50", Options.exact()) == "$176,917.50"


def test_cents_always_below_threshold():
    o = Options(cents="always")
    assert pp("$4.25", o) == "$4.25"
    assert pp("$9,999.99", o) == "$9,999.99"


def test_cents_never_rounds_to_whole_unit():
    o = Options(cents="never")
    assert pp("$39.90 each", o) == "about $40 each"
    assert pp("$39.00 each", o) == "$39 each"


def test_year_style_cardinal_leaves_years():
    assert pp("in 1973.", Options(year_style="cardinal")) == "in 1973."


def test_american_year():
    assert pp("in 2005", Options(and_style="american")) == "in two thousand five"


def test_custom_negative_word():
    assert pp("a low of -2", Options(negative_word="minus")) == "a low of minus 2"


def test_hedge_none_rounds_silently():
    assert pp("$192 million", Options(hedge=None)) == "$190 million"


def test_spans_report_original_positions():
    text = "in 1973 it cost $192 million"
    _, spans = prepass(text, D)
    assert [(s.original, s.category) for s in spans] == [("1973", "year"), ("$192 million", "money")]
    for s in spans:
        assert text[s.start:s.end] == s.original
