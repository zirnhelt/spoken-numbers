import json
from pathlib import Path

import pytest

from spoken_numbers import Options, Span, explain, speak
from spoken_numbers.postpass import postpass

CORPUS = [json.loads(l)["text"] for l in Path(__file__).with_name("corpus.jsonl").read_text().splitlines() if l]


# --- post-pass ---------------------------------------------------------------
def test_american_drops_and_between_number_words():
    assert postpass("four hundred and fifteen thousand", Options(and_style="american")) == "four hundred fifteen thousand"


@pytest.mark.parametrize("prose", ["bread and butter", "one, two and three"])
def test_american_leaves_prose_and(prose):
    assert postpass(prose, Options(and_style="american")) == prose


def test_american_applies_inside_a_number_phrase():
    assert postpass("a hundred and one dalmatians", Options(and_style="american")) == "a hundred one dalmatians"


def test_en_ca_per_cent():
    assert postpass("thirty-eight percent", Options()) == "thirty-eight per cent"


def test_en_us_percent():
    assert postpass("thirty-eight percent", Options(locale="en-US")) == "thirty-eight percent"


def test_percent_after_non_number_is_left():
    assert postpass("the percent sign", Options()) == "the percent sign"


# --- pipeline ----------------------------------------------------------------
def test_speak_end_to_end():
    out = speak("COP31 opened on November 20th, 2026 with $176,917.50 for 415,000 people.")
    assert out == ("COP31 opened on November twentieth, twenty twenty-six with about one hundred and "
                   "eighty thousand dollars for about four hundred and twenty thousand people.")


def test_spell_identifiers():
    assert speak("COP31 ended.", Options(identifiers="spell")) == "C O P thirty-one ended."


def test_explain_reports_our_decisions():
    text = "COP31 in 1973 cost $192 million"
    spans = explain(text)
    assert all(isinstance(s, Span) for s in spans)
    assert [(s.original, s.category) for s in spans] == [
        ("COP31", "identifier"), ("1973", "year"), ("$192 million", "money")]
    for s in spans:
        assert text[s.start:s.end] == s.original


# --- review focus --------------------------------------------------------------
@pytest.mark.parametrize("tag", ["[pause:1200]", "[laughs]", "[pause:300]"])
def test_bracket_tags_untouched(tag):
    assert speak(f"Right. {tag} In 2026 it grew.") == f"Right. {tag} In twenty twenty-six it grew."


def test_sentence_final_punctuation_survives():
    assert speak("It ended in 2026.") == "It ended in twenty twenty-six."
    assert speak("It cost $8.3 million, then more.") == "It cost eight point three million dollars, then more."


@pytest.mark.parametrize("text", CORPUS)
def test_idempotent_over_corpus(text):
    once = speak(text)
    assert speak(once) == once


@pytest.mark.parametrize("text", ["No numbers here at all.", "会議は始まる", ""])
def test_digit_free_text_unchanged(text):
    assert speak(text) == text


# --- hundreds-style ranges ---------------------------------------------------
@pytest.mark.parametrize("text, expected", [
    ("He says between 1,100 and 1,300 is the sweet spot.",
     "He says between eleven hundred and thirteen hundred is the sweet spot."),
    ("1,100 to 1,300 people", "eleven hundred to thirteen hundred people"),
    ("from 2,500 to 3,000 seats", "from twenty-five hundred to three thousand seats"),
    ("between 1,000 and 2,000", "between one thousand and two thousand"),
])
def test_hundreds_style_in_ranges(text, expected):
    assert speak(text) == expected


def test_hundreds_style_alone_only_below_two_thousand():
    assert speak("Around 1,300 people attended.") == "Around thirteen hundred people attended."
    assert speak("over 8,600 homes") == "over eight thousand six hundred homes"


def test_hundreds_option():
    assert speak("Around 1,300 people", Options(hundreds="ranges")) == (
        "Around one thousand three hundred people")
    assert speak("1,100 to 1,300 people", Options(hundreds="ranges")) == (
        "eleven hundred to thirteen hundred people")
    assert speak("1,100 to 1,300 people", Options(hundreds="never")) == (
        "one thousand one hundred to one thousand three hundred people")


# "between X and Y" is one range for rounding too: hedged once, not on each end.
@pytest.mark.parametrize("text, expected", [
    ("between 15,500 and 16,700 hectares", "between about sixteen thousand and seventeen thousand hectares"),
    ("between 15,000 and 15,400 people", "between fifteen thousand and fifteen thousand four hundred people"),
])
def test_between_range_hedged_once(text, expected):
    assert speak(text) == expected
