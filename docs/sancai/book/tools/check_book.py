#!/usr/bin/env python3
"""Static checks for the Sancai design book.

Usage:
    python3 docs/sancai/book/tools/check_book.py

Checks the book as a file:// static site: chapter registry, required chrome,
inline SVG accessibility, tag balance, figure scroll contracts, internal
links, duplicate ids, placeholders, and external runtime dependencies.
Exits non-zero if any ERROR is found.
"""
from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag

BOOK = Path(__file__).resolve().parent.parent
JS = BOOK / "assets" / "book.js"

CHAPTER_RE = re.compile(r'\{\s*id:\s*"([^"]+)",\s*part:\s*"[^"]*",\s*title:\s*"[^"]*",\s*file:\s*"([^"]+)"\s*\}')
# "TODO" is also a first-class product term in this book (staged TODOs), so
# only flag the marker form, not every mention.
PLACEHOLDER_RE = re.compile(r"\b(TBD|lorem ipsum|待补|占位)\b|TODO\s*[:：]", re.IGNORECASE)
HREF_RE = re.compile(r'href="([^"]+)"')
SRC_RE = re.compile(r'src="([^"]+)"')
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
FIGURE_WRAPPER_RE = re.compile(
    r'<div\b[^>]*(?:class="figure-scroll"|style="[^"]*overflow-x:auto)[^>]*>'
)


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.scripts: list[str] = []
        self.styles: list[str] = []
        self.images: list[str] = []
        self.tags: list[str] = []
        self.svg_titles: list[bool] = []
        self.stack: list[tuple[str, tuple[int, int]]] = []
        self.balance_errors: list[str] = []
        self._in_svg = 0
        self._svg_has_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = dict(attrs)
        self.tags.append(tag)
        if tag not in VOID_TAGS:
            self.stack.append((tag, self.getpos()))
        if "id" in attrs_dict and attrs_dict["id"]:
            self.ids.append(attrs_dict["id"])  # type: ignore[arg-type]
        if tag == "a" and attrs_dict.get("href"):
            self.links.append(("href", attrs_dict["href"]))  # type: ignore[arg-type]
        if tag == "script" and attrs_dict.get("src"):
            self.scripts.append(attrs_dict["src"])  # type: ignore[arg-type]
        if tag == "link" and attrs_dict.get("href"):
            self.styles.append(attrs_dict["href"])  # type: ignore[arg-type]
        if tag == "img" and attrs_dict.get("src"):
            self.images.append(attrs_dict["src"])  # type: ignore[arg-type]
        if tag == "svg":
            self._in_svg += 1
            self._svg_has_title = False
        if tag == "title" and self._in_svg:
            self._svg_has_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.balance_errors.append(f"unexpected </{tag}> at {self.getpos()}")
        elif self.stack[-1][0] != tag:
            expected, pos = self.stack[-1]
            self.balance_errors.append(
                f"</{tag}> at {self.getpos()} closes <{expected}> opened at {pos}"
            )
        else:
            self.stack.pop()
        if tag == "svg" and self._in_svg:
            self.svg_titles.append(self._svg_has_title)
            self._in_svg -= 1
            self._svg_has_title = False

    def finish(self) -> None:
        for tag, pos in self.stack:
            self.balance_errors.append(f"unclosed <{tag}> opened at {pos}")


def chapter_registry() -> list[tuple[str, str]]:
    text = JS.read_text(encoding="utf-8")
    return CHAPTER_RE.findall(text)


def check_page(path: Path, chapter_id: str | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    raw = path.read_text(encoding="utf-8")
    p = PageParser()
    p.feed(raw)
    p.close()
    p.finish()
    errors.extend(f"{path.name}: {e}" for e in p.balance_errors)

    if chapter_id is not None:
        expected = f'data-chapter="{chapter_id}"'
        if expected not in raw:
            errors.append(f"{path.name}: missing {expected}")
        if 'id="sidebar"' not in raw:
            errors.append(f"{path.name}: missing sidebar mount")
        if 'id="chapter-nav"' not in raw:
            errors.append(f"{path.name}: missing chapter-nav mount")
        if 'src="assets/book.js"' not in raw:
            errors.append(f"{path.name}: missing assets/book.js")
        if 'href="assets/book.css"' not in raw:
            errors.append(f"{path.name}: missing assets/book.css")
        if "<svg" not in raw:
            errors.append(f"{path.name}: no inline SVG")
        if "<h1" not in raw:
            errors.append(f"{path.name}: no h1")

    dupes = {x for x in p.ids if p.ids.count(x) > 1}
    if dupes:
        errors.append(f"{path.name}: duplicate ids: {', '.join(sorted(dupes))}")

    for href in p.links:
        target = href[1]
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        base, _ = urldefrag(target)
        if not base:
            continue
        candidate = (path.parent / base).resolve()
        if not candidate.exists():
            errors.append(f"{path.name}: broken link {target}")

    for src in p.scripts + p.styles + p.images:
        if src.startswith(("http://", "https://", "data:")):
            errors.append(f"{path.name}: external runtime dependency {src}")
            continue
        candidate = (path.parent / src).resolve()
        if not candidate.exists():
            errors.append(f"{path.name}: missing asset {src}")

    for ok in p.svg_titles:
        if not ok:
            warnings.append(f"{path.name}: an SVG has no <title>")
            break

    figures = len(re.findall(r"<figure\b", raw))
    wrappers = FIGURE_WRAPPER_RE.findall(raw)
    if figures != len(wrappers):
        errors.append(
            f"{path.name}: {figures} figure(s) but {len(wrappers)} scroll wrapper(s)"
        )
    for wrapper in wrappers:
        if 'role="group"' not in wrapper or "aria-label=" not in wrapper:
            errors.append(
                f"{path.name}: figure scroll wrapper lacks role=group/aria-label"
            )
            break

    if PLACEHOLDER_RE.search(raw):
        errors.append(f"{path.name}: contains placeholder text")

    return errors, warnings


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not JS.exists():
        print("ERROR: assets/book.js missing")
        return 1

    chapters = chapter_registry()
    if len(chapters) != 24:
        errors.append(f"chapter registry has {len(chapters)} entries; expected 24")

    pages: list[tuple[Path, str | None]] = [(BOOK / "index.html", None)]
    pages += [(BOOK / filename, cid) for cid, filename in chapters]

    for path, cid in pages:
        if not path.exists():
            errors.append(f"missing page: {path.name}")
            continue
        e, w = check_page(path, cid)
        errors.extend(e)
        warnings.extend(w)

    print(f"Pages checked: {sum(1 for p, _ in pages if p.exists())}/{len(pages)}")
    print(f"Registry entries: {len(chapters)}")
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    if errors:
        print(f"\nFAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"\nOK: 0 errors, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
