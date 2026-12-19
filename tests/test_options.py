import pytest

from spoken_numbers.options import Options


def test_default_is_podcast_preset():
    assert Options() == Options.podcast()


def test_defaults_match_spec():
    o = Options()
    assert (o.round_above, o.sig_figs, o.hedge) == (10_000, 2, "about")
    assert (o.cents, o.and_style, o.negative_word) == ("drop_if_rounded", "british", "negative")
    assert (o.year_style, o.identifiers, o.locale) == ("paired", "leave", "en-CA")


def test_exact_disables_rounding():
    assert Options.exact().round_above is None


@pytest.mark.parametrize(
    "field,value",
    [("and_style", "welsh"), ("cents", "sometimes"), ("year_style", "roman"),
     ("identifiers", "shout"), ("locale", "fr-CA"), ("sig_figs", 0)],
)
def test_invalid_values_raise(field, value):
    with pytest.raises(ValueError):
        Options(**{field: value})
