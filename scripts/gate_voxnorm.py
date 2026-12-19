"""Run voxnorm alone over tests/corpus.jsonl and dump input/output pairs by category.

Usage: python scripts/gate_voxnorm.py [--corpus tests/corpus.jsonl] [--out docs/gate-voxnorm-raw.md]
The graded verdict lives in docs/gate-voxnorm.md; this script only produces the raw evidence.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import voxnorm


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, default=Path("tests/corpus.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("docs/gate-voxnorm-raw.md"))
    a = ap.parse_args()
    rows = [json.loads(l) for l in a.corpus.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_cat: dict[str, list[tuple[str, str, str]]] = {}
    for r in rows:
        out = voxnorm.normalize(r["text"], lang="en")
        for c in r["categories"]:
            by_cat.setdefault(c, []).append((r["id"], r["text"], out))
    lines = [f"# voxnorm {voxnorm.__version__ if hasattr(voxnorm, '__version__') else ''} raw output\n"]
    for c in sorted(by_cat):
        lines.append(f"\n## {c} ({len(by_cat[c])})\n")
        for rid, text, out in by_cat[c]:
            lines.append(f"- `{rid}`\n  - in:  {text}\n  - out: {out}\n")
    a.out.write_text("".join(lines), encoding="utf-8")
    print(f"{len(rows)} sentences → {a.out}")


if __name__ == "__main__":
    main()
