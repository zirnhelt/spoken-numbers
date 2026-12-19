"""Build tests/corpus.jsonl from podcast scripts: real sentences that carry numbers.

Usage: python scripts/build_corpus.py --scripts DIR --out tests/corpus.jsonl [--per-category 25]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

TURN = re.compile(r"^\*\*(?:RILEY|CASEY):\*\*\s*(.*)")
TAG = re.compile(r"\[[^\]]*\]")
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'$€£(])")

# Order matters only for readability; a sentence can carry several categories.
CATEGORIES: dict[str, re.Pattern[str]] = {
    "identifier": re.compile(
        r"\b(?:[A-Z][A-Za-z]*-?\d+[A-Za-z0-9-]*|[a-z]+\d+[A-Za-z0-9-]*|\d+(?!(?:st|nd|rd|th|s)\b)[A-Za-z]+\b|#\d+|\d+\.\d+\.\d+)"
    ),
    "money": re.compile(r"(?:US|C|CA)?[$€£]\d"),
    "percent": re.compile(r"\d\s*(?:%|per ?cent|percent)"),
    "range": re.compile(r"\b\d{2,4}[-–/]\d{2,4}\b"),
    "time": re.compile(r"\b\d{1,2}:\d{2}\b"),
    "negative": re.compile(r"(?<![\w-])[-−]\d"),
    "decade": re.compile(r"\b\d{2,4}s\b"),
    "measurement": re.compile(r"\b\d[\d,.]*-[a-z]+"),
    "ordinal": re.compile(r"\b\d+(?:st|nd|rd|th)\b"),
    "comma_number": re.compile(r"\b\d{1,3}(?:,\d{3})+\b"),
    "decimal": re.compile(r"\b\d+\.\d+\b"),
    "year": re.compile(r"\b(?:1[89]|20)\d{2}\b"),
    "integer": re.compile(r"\b\d+\b"),
}


def sentences(script: Path):
    for n, line in enumerate(script.read_text(encoding="utf-8").splitlines()):
        m = TURN.match(line)
        if not m:
            continue
        for s in SENTENCE.split(TAG.sub("", m.group(1)).strip()):
            s = re.sub(r"\s+", " ", s).strip()
            if re.search(r"\d", s) and 4 <= len(s.split()) <= 60:
                yield n, s


def build(scripts_dir: Path, per_category: int) -> list[dict]:
    picked: dict[str, dict] = {}
    counts = {c: 0 for c in CATEGORIES}
    seen_ids: dict[str, int] = {}
    scripts = sorted(scripts_dir.glob("podcast_script_*.txt"), reverse=True)  # newest first
    for script in scripts:
        date = re.search(r"\d{4}-\d{2}-\d{2}", script.name).group()
        for n, s in sentences(script):
            if s in picked:
                continue
            cats = [c for c, p in CATEGORIES.items() if p.search(s)]
            # A plain integer only counts as its own category if nothing richer matched.
            if len(cats) > 1 and "integer" in cats:
                cats.remove("integer")
            # Identifiers are the riskiest reading, so pick them for variety:
            # at most 2 sentences per identifier, and a larger cap overall.
            if "identifier" in cats:
                ids = CATEGORIES["identifier"].findall(s)
                if all(seen_ids.get(i, 0) >= 2 for i in ids):
                    cats.remove("identifier")
                else:
                    for i in ids:
                        seen_ids[i] = seen_ids.get(i, 0) + 1
            caps = {c: (40 if c == "identifier" else per_category) for c in cats}
            if not cats or not any(counts[c] < caps[c] for c in cats):
                continue
            for c in cats:
                counts[c] += 1
            picked[s] = {
                "id": f"{date}:{n}",
                "text": s,
                "categories": cats,
                "source": script.name,
            }
    return sorted(picked.values(), key=lambda r: r["id"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scripts", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--per-category", type=int, default=25)
    a = ap.parse_args()
    rows = build(a.scripts, a.per_category)
    a.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tally: dict[str, int] = {}
    for r in rows:
        for c in r["categories"]:
            tally[c] = tally.get(c, 0) + 1
    print(f"{len(rows)} sentences →", ", ".join(f"{c} {n}" for c, n in sorted(tally.items())))


if __name__ == "__main__":
    main()
