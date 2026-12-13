#!/usr/bin/env python3
"""Compare the blog's HTML against a reference copy — usually the pre-refactor site.

    python3 scripts/check.py                     # rebuild and check the committed HTML
    python3 scripts/check.py --against ../old    # compare with an old copy of the site

For each page it reports three levels:

    bytes       the file is character-for-character identical
    structure   same tags, attributes and text; only whitespace or character
                entities differ (this is what decides the exit code)
    text        the visible text is identical

Exit status is 0 when every page has the same structure and text, 1 otherwise.
Only the standard library is used.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402  (local module)

ROOT = build.ROOT


class Tokenizer(HTMLParser):
    """Turn HTML into tags, attributes and whitespace-collapsed text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[tuple] = []

    def handle_starttag(self, tag, attrs):
        self.events.append(("start", tag, tuple(sorted(attrs))))

    def handle_startendtag(self, tag, attrs):
        self.events.append(("start", tag, tuple(sorted(attrs))))
        self.events.append(("end", tag))

    def handle_endtag(self, tag):
        self.events.append(("end", tag))

    def handle_data(self, data):
        text = " ".join(data.split())
        if text:
            self.events.append(("text", text))


def tokenize(source: str) -> list[tuple]:
    parser = Tokenizer()
    parser.feed(source)
    parser.close()
    return parser.events


def structure(source: str) -> list[tuple]:
    """Tags, attributes and text, with whitespace-only differences removed."""
    return tokenize(source)


def plain_text(source: str) -> list[str]:
    return [event[1] for event in tokenize(source) if event[0] == "text"]


def compare(reference: str, current: str) -> tuple[bool, bool]:
    return structure(reference) == structure(current), plain_text(reference) == plain_text(current)


def collect(reference_dir: Path, files: dict[str, str]) -> list[str]:
    problems: list[str] = []
    rows = []
    for name in sorted(files):
        if not name.endswith(".html"):
            continue  # the reference copy holds pages only; sitemap.xml is build output too
        ref_path = reference_dir / name
        if not ref_path.exists():
            problems.append("%s: missing in the reference copy" % name)
            continue
        reference = ref_path.read_text(encoding="utf-8")
        current = files[name]
        if reference == current:
            rows.append((name, "same", "same", "same"))
            continue
        same_structure, same_text = compare(reference, current)
        rows.append(
            (
                name,
                "diff",
                "same" if same_structure else "DIFF",
                "same" if same_text else "DIFF",
            )
        )
        if not same_structure or not same_text:
            problems.append("%s: structure or text differs" % name)

    width = max(len(row[0]) for row in rows) if rows else 10
    print("%-*s  %-6s  %-6s  %s" % (width, "file", "bytes", "struct", "text"))
    for name, a, b, c in rows:
        print("%-*s  %-6s  %-6s  %s" % (width, name, a, b, c))
    same_bytes = sum(1 for row in rows if row[1] == "same")
    print("\n%d/%d pages byte-identical, %d/%d structurally identical" % (
        same_bytes, len(rows), len(rows) - len(problems), len(rows)))
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--against",
        type=Path,
        help="directory holding a reference copy of the site (index.html, blocks.html, posts/)",
    )
    args = parser.parse_args(argv)

    site = build.Site()
    problems = site.validate()
    if problems:
        for problem in problems:
            print("data problem:", problem)
        return 2

    files = site.outputs()

    # 1) the committed pages must be what the sources produce
    stale = []
    with tempfile.TemporaryDirectory() as tmp:
        build.write_all(files, Path(tmp))
        for name, content in files.items():
            built = (Path(tmp) / name).read_text(encoding="utf-8")
            committed = (ROOT / name).read_text(encoding="utf-8") if (ROOT / name).exists() else ""
            if built != committed:
                stale.append(name)
    if stale:
        print("stale pages (rebuild with scripts/build.py):")
        for name in stale:
            print("  -", name)
        return 1
    print("ok: committed HTML matches content/ + templates/ (%d pages)\n" % len(files))

    if args.against:
        reference = args.against.resolve()
        if not reference.is_dir():
            print("not a directory:", reference)
            return 2
        problems = collect(reference, files)
        if problems:
            print()
            for problem in problems:
                print("  !", problem)
            return 1
        print("\nall pages match the reference copy")
        return 0

    # 2) without a reference: only check that referenced files exist
    for name in ("style.css", "sitemap.xml", "robots.txt", ".nojekyll"):
        if not (ROOT / name).exists():
            print("missing static file:", name)
            return 1
    print("ok: static files present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
