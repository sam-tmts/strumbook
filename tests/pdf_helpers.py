"""Helpers for inspecting built books with pypdf."""

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ArrayObject, ContentStream, DictionaryObject

FIXTURES = Path(__file__).parent / "fixtures" / "carols"
STRIP_CELLS = 28  # Index, A-Z, Reference


@dataclass(frozen=True)
class Link:
    rect: tuple[float, float, float, float]
    target: int  # zero-based page number

    @property
    def size(self) -> tuple[float, float]:
        x0, y0, x1, y1 = self.rect
        return (round(x1 - x0, 1), round(y1 - y0, 1))


def text_of(reader: PdfReader) -> str:
    """All extracted text with whitespace collapsed."""
    return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in reader.pages))


def _target_page(reader: PdfReader, dest: object) -> int:
    """Resolve an explicit or named destination to a page number."""
    if isinstance(dest, ArrayObject):
        return reader.get_page_number(dest[0].get_object())
    name = str(dest)
    named = reader.named_destinations[name]
    return reader.get_destination_page_number(named)


def links_on(reader: PdfReader, page_number: int) -> list[Link]:
    links = []
    for ref in reader.pages[page_number].get("/Annots", []):
        annot = ref.get_object()
        if annot.get("/Subtype") != "/Link":
            continue
        action = annot.get("/A")
        action = action.get_object() if action is not None else DictionaryObject()
        dest = annot.get("/Dest", action.get("/D"))
        if dest is None:
            continue
        x0, y0, x1, y1 = (float(v) for v in annot["/Rect"])
        rect = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        links.append(Link(rect, _target_page(reader, dest.get_object())))
    return links


def split_links(reader: PdfReader, page_number: int) -> tuple[list[Link], list[Link]]:
    """Return (strip links left to right, all other links) for a page.

    The strip is the equal-sized links in the bottom band of the page. Its cell
    count depends on the style and options.
    """
    height = float(reader.pages[page_number].mediabox.height)
    links = links_on(reader, page_number)
    strip = [link for link in links if (link.rect[1] + link.rect[3]) / 2 < height / 4]
    strip.sort(key=lambda link: link.rect[0])
    return strip, [link for link in links if link not in strip]


@dataclass(frozen=True)
class BookMap:
    """Where things are, from the top-level bookmarks."""

    titles: list[str]  # bookmark titles in order
    pages: list[int]  # first page of each bookmark
    page_count: int

    def first_page(self, title: str) -> int:
        return self.pages[self.titles.index(title)]

    def pages_of(self, title: str) -> range:
        i = self.titles.index(title)
        end = self.pages[i + 1] if i + 1 < len(self.pages) else self.page_count
        return range(self.pages[i], end)


def book_map(reader: PdfReader) -> BookMap:
    top = [item for item in reader.outline if not isinstance(item, list)]
    return BookMap(
        titles=[item.title for item in top],
        pages=[reader.get_destination_page_number(item) for item in top],
        page_count=len(reader.pages),
    )


# Positions and sizes on a page (issue #46).


@dataclass(frozen=True)
class Run:
    """A piece of real text: where its baseline is and how big it is."""

    text: str
    x: float
    top: float  # baseline's distance from the top of the page, in points
    size: float


def runs_on(reader: PdfReader, page_number: int) -> list[Run]:
    page = reader.pages[page_number]
    height = float(page.mediabox.height)
    found: list[Run] = []

    def visit(text: str, cm: list[float], tm: list[float], _font: object, size: float):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            found.append(Run(text.strip(), x, height - y, size))

    page.extract_text(visitor_text=visit)
    return found


def run_with(
    reader: PdfReader, page_number: int, text: str, *, whole: bool = False
) -> Run:
    """The one piece of text on the page that starts with `text` (or is it, if whole)."""
    matches = [
        r
        for r in runs_on(reader, page_number)
        if (r.text == text if whole else r.text.startswith(text))
    ]
    assert len(matches) == 1, f"{text!r}: found {matches}"
    return matches[0]


def diagram_widths(reader: PdfReader, page_number: int) -> list[float]:
    """Width in points of each chord diagram drawn on the page.

    A diagram is four vertical lines (the strings) of the same length starting at the
    same height, so its width is from the first string to the last.
    """
    page = reader.pages[page_number]
    stream = ContentStream(page.get_contents(), reader)
    ident = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    def times(m: tuple[float, ...], n: tuple[float, ...]) -> tuple[float, ...]:
        return (
            m[0] * n[0] + m[1] * n[2],
            m[0] * n[1] + m[1] * n[3],
            m[2] * n[0] + m[3] * n[2],
            m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4],
            m[4] * n[1] + m[5] * n[3] + n[5],
        )

    ctm, saved = ident, []
    path: list[tuple[float, float]] = []
    strings: list[tuple[float, float, float]] = []  # x, top, length
    for operands, op in stream.operations:
        if op == b"q":
            saved.append(ctm)
        elif op == b"Q":
            ctm = saved.pop() if saved else ident
        elif op == b"cm":
            ctm = times(tuple(float(v) for v in operands), ctm)
        elif op == b"m":
            path = [(float(operands[0]), float(operands[1]))]
        elif op == b"l":
            path.append((float(operands[0]), float(operands[1])))
        elif op == b"S":
            if len(path) == 2:
                (x0, y0), (x1, y1) = (
                    (
                        p[0] * ctm[0] + p[1] * ctm[2] + ctm[4],
                        p[0] * ctm[1] + p[1] * ctm[3] + ctm[5],
                    )
                    for p in path
                )
                if (
                    abs(x0 - x1) < 0.01 and abs(y0 - y1) > 20
                ):  # not the link strip's icon
                    strings.append((x0, round(min(y0, y1), 1), round(abs(y0 - y1), 1)))
            path = []
        elif op in (b"f", b"n", b"h", b"B", b"s"):
            path = []
    rows: dict[tuple[float, float], list[float]] = {}
    for x, top, length in strings:
        rows.setdefault((top, length), []).append(x)
    widths = []
    for xs in rows.values():
        xs.sort()
        for i in range(0, len(xs) - len(xs) % 4, 4):
            widths.append(xs[i + 3] - xs[i])
    return widths
