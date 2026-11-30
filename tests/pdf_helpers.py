"""Helpers for inspecting built books with pypdf."""

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ArrayObject, ContentStream, DictionaryObject

FIXTURES = Path(__file__).parent / "fixtures" / "carols"
STRIP_TOP = 59.5  # 21mm in points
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

    The strip is the equal-sized links at the foot of the page, 5-16mm up; its cell
    count depends on the style and options. The body stops at the 26mm margin, so a
    link is strip only if its top is below 21mm.
    """
    links = links_on(reader, page_number)
    strip = [link for link in links if link.rect[3] < STRIP_TOP]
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


def _drawn(reader: PdfReader, page_number: int):
    """Walk a page's drawing. Yields ("stroke", points) and ("fill", subpaths) with
    every point in points from the page's left edge and TOP, so y grows downwards."""
    page = reader.pages[page_number]
    height = float(page.mediabox.height)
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

    def where(ctm: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
        return (
            x * ctm[0] + y * ctm[2] + ctm[4],
            height - (x * ctm[1] + y * ctm[3] + ctm[5]),
        )

    ctm, saved = ident, []
    paths: list[list[tuple[float, float]]] = []
    for operands, op in stream.operations:
        if op == b"q":
            saved.append(ctm)
        elif op == b"Q":
            ctm = saved.pop() if saved else ident
        elif op == b"cm":
            ctm = times(tuple(float(v) for v in operands), ctm)
        elif op == b"m":
            paths.append([where(ctm, float(operands[0]), float(operands[1]))])
        elif op in (b"l", b"c", b"v", b"y") and paths:
            x, y = float(operands[-2]), float(operands[-1])
            paths[-1].append(where(ctm, x, y))
        elif op == b"S":
            yield "stroke", [p for path in paths for p in path]
            paths = []
        elif op in (b"f", b"f*", b"B", b"b"):
            yield "fill", paths
            paths = []
        elif op == b"n":
            paths = []


def diagram_widths(reader: PdfReader, page_number: int) -> list[float]:
    """Width in points of each chord diagram drawn on the page.

    A diagram is four vertical lines (the strings) of the same length starting at the
    same height, so its width is from the first string to the last.
    """
    rows: dict[tuple[float, float], list[float]] = {}
    for kind, points in _drawn(reader, page_number):
        if kind == "stroke" and len(points) == 2:
            (x0, y0), (x1, y1) = points
            # Over 20pt long, so not the link strip's icon.
            if abs(x0 - x1) < 0.01 and abs(y0 - y1) > 20:
                rows.setdefault(
                    (round(min(y0, y1), 1), round(abs(y0 - y1), 1)), []
                ).append(x0)
    widths = []
    for xs in rows.values():
        xs.sort()
        for i in range(0, len(xs) - len(xs) % 4, 4):
            widths.append(xs[i + 3] - xs[i])
    return widths


def chord_label_heights(
    reader: PdfReader, page_number: int, column_x: float
) -> list[float]:
    """Heights in points of the chord names drawn above the first row of diagrams in
    the diagram column (right of `column_x`), one per line, top to bottom.

    Chord names are outlined shapes, not text. Shapes right of the column edge and
    above the first diagram's strings are grouped into lines by their vertical overlap.
    """
    strings = []
    shapes = []
    for kind, points in _drawn(reader, page_number):
        if kind == "stroke" and len(points) == 2:
            (x0, y0), (x1, y1) = points
            if x0 >= column_x and abs(x0 - x1) < 0.01 and abs(y0 - y1) > 20:
                strings.append(min(y0, y1))
        elif kind == "fill":
            for path in points:
                ys = [y for _, y in path]
                if path and min(x for x, _ in path) >= column_x:
                    shapes.append((min(ys), max(ys)))
    if not strings:
        return []
    shapes = sorted(s for s in shapes if s[1] <= min(strings) + 0.5)
    lines: list[list[float]] = []
    for top, bottom in shapes:
        if lines and top <= lines[-1][1] + 0.3:
            lines[-1][1] = max(lines[-1][1], bottom)
        else:
            lines.append([top, bottom])
    return [bottom - top for top, bottom in lines]


def first_diagram_top(reader: PdfReader, page_number: int) -> float:
    """Distance from the page's top to the top of the highest chord diagram."""
    tops = [
        min(y0, y1)
        for kind, points in _drawn(reader, page_number)
        if kind == "stroke" and len(points) == 2
        for (x0, y0), (x1, y1) in [points]
        if abs(x0 - x1) < 0.01 and abs(y0 - y1) > 20
    ]
    assert tops, "no chord diagrams found on the page"
    return min(tops)
