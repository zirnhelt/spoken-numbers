"""Command line: spoken-numbers "text" | --file PATH [--explain] [--exact]."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import explain, speak
from .options import Options


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="spoken-numbers", description="Rewrite numbers as words for TTS.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("text", nargs="?", help="text to speak")
    src.add_argument("--file", type=Path, help="read text from a file, line by line")
    ap.add_argument("--explain", action="store_true", help="list the decisions made, tab-separated")
    ap.add_argument("--exact", action="store_true", help="never round")
    a = ap.parse_args(argv)
    opts = Options.exact() if a.exact else Options()
    text = a.file.read_text(encoding="utf-8") if a.file else a.text

    if a.explain:
        print("start\tend\tcategory\trule\toriginal\toutput")
        for s in explain(text, opts):
            print(f"{s.start}\t{s.end}\t{s.category}\t{s.rule}\t{s.original}\t{s.output}")
    elif a.file:
        sys.stdout.write("".join(speak(line, opts) + "\n" for line in text.splitlines()))
    else:
        print(speak(text, opts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
