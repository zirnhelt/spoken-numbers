import json
from pathlib import Path

import pytest
import voxnorm

from spoken_numbers.identifiers import mask, unmask

CORPUS = [json.loads(l)["text"] for l in Path(__file__).with_name("corpus.jsonl").read_text().splitlines() if l]

MASKED = ["COP31", "M87", "ESP32-C3", "FT8", "A85", "TOI-2535", "C-39", "#569", "2.0.0",
          "Sentinel-1", "Kepler-413b", "3D", "BME280", "WD-40", "France24", "s5i", "316L",
          "28BYJ-48", "COVID-19"]
NOT_MASKED = ["2026", "415,000", "$8.3", "93-year-old", "1997-98", "-2", "20th", "5:30",
              "1990s", "80s", "mid-2030s", "4.6-fold", "16GB", "500ms", "5km", "12V", "2x",
              "US$3.9", "€112", "1080p"]


@pytest.mark.parametrize("token", MASKED)
def test_identifier_is_masked(token):
    masked, saved = mask(f"See {token} today.")
    assert saved == [token]
    assert token not in masked


@pytest.mark.parametrize("token", NOT_MASKED)
def test_non_identifier_is_left(token):
    masked, saved = mask(f"See {token} today.")
    assert saved == []
    assert masked == f"See {token} today."


def test_toi_keeps_trailing_letter_outside():
    masked, saved = mask("Start with TOI-2535 b.")
    assert saved == ["TOI-2535"]
    assert masked.endswith(" b.")


def test_sentinel_survives_voxnorm():
    masked, saved = mask("COP31 met on November 20th, 2026 with 415,000 people.")
    assert unmask(voxnorm.normalize(masked, lang="en"), saved, "leave").startswith("COP31 met")


@pytest.mark.parametrize("text", CORPUS)
def test_leave_round_trips_corpus(text):
    assert unmask(*mask(text), "leave") == text


@pytest.mark.parametrize(
    "token,spoken",
    [("COP31", "C O P thirty-one"), ("C-39", "C thirty-nine"), ("#569", "number five hundred and sixty-nine"),
     ("2.0.0", "two point zero point zero"), ("ESP32-C3", "E S P thirty-two C three")],
)
def test_spell_policy(token, spoken):
    assert unmask(*mask(token), "spell") == spoken
