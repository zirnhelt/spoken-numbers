"""Every real sentence in the corpus speaks exactly as hand-reviewed.

To change an expectation, change the code, re-run scripts that regenerate
"expected", and review the diff line by line before committing.
"""

import json
from pathlib import Path

import pytest

from spoken_numbers import speak

ROWS = [json.loads(l) for l in Path(__file__).with_name("corpus.jsonl").read_text().splitlines() if l]


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_corpus_sentence(row):
    assert speak(row["text"]) == row["expected"]
