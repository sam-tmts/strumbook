"""Helpers for inspecting built books with pypdf."""

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject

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


@dataclass(frozen=True)
class Run:
    """A piece of text as drawn: its left edge, baseline (down from the page top),
    size, fill colour as hex, and whether its font is bold."""

    text: str
    x: float
    y: float
    size: float
    colour: str
    bold: bool


def _hex(parts: list[float]) -> str:
    return "#" + "".join(f"{round(float(v) * 255):02x}" for v in parts)


def _fill_colours(page: object, reader: PdfReader) -> dict[tuple[float, float], str]:
    """Fill colour of the text block drawn from each `q ... cm` origin."""
    from pypdf.generic import ContentStream

    stream = ContentStream(page.get_contents(), reader)  # type: ignore[attr-defined]
    colours: dict[tuple[float, float], str] = {}
    stack: list[tuple[str, tuple[float, float]]] = []
    colour, origin = "#000000", (0.0, 0.0)
    for operands, op in stream.operations:
        if op == b"q":
            stack.append((colour, origin))
        elif op == b"Q" and stack:
            colour, origin = stack.pop()
        elif op == b"cm":
            origin = (round(float(operands[4]), 1), round(float(operands[5]), 1))
        elif op in (b"scn", b"sc", b"rg") and len(operands) == 3:
            colour = _hex(operands)
        elif op == b"BT":
            colours[origin] = colour
    return colours


def runs_on(reader: PdfReader, page_number: int) -> list[Run]:
    """Every piece of text on a page with where, how big and what colour it is."""
    page = reader.pages[page_number]
    colours = _fill_colours(page, reader)
    runs: list[Run] = []

    def visit(text: str, cm: list[float], tm: list[float], font: object, size: float):
        if not text.strip():
            return
        origin = (round(cm[4], 1), round(cm[5], 1))
        base = str(font.get("/BaseFont", "")) if font is not None else ""  # type: ignore[attr-defined]
        runs.append(
            Run(
                text=text,
                x=round(cm[4] + tm[4], 1),
                y=round(float(page.mediabox.height) - (cm[5] + tm[5]), 1),
                size=round(float(size), 1),
                colour=colours.get(origin, "#000000"),
                bold="bold" in base.lower(),
            )
        )

    page.extract_text(visitor_text=visit)
    return runs


def run_with(runs: list[Run], text: str) -> Run:
    """The one run whose text contains `text`."""
    found = [r for r in runs if text in r.text]
    assert len(found) == 1, f"{len(found)} runs contain {text!r}: {found}"
    return found[0]


def rules_on(reader: PdfReader, page_number: int) -> int:
    """How many thin lines in the book's rule colour are filled on a page."""
    from pypdf.generic import ContentStream

    stream = ContentStream(reader.pages[page_number].get_contents(), reader)
    colour, stack, count = "#000000", [], 0
    for operands, op in stream.operations:
        if op == b"q":
            stack.append(colour)
        elif op == b"Q" and stack:
            colour = stack.pop()
        elif op in (b"scn", b"sc", b"rg") and len(operands) == 3:
            colour = _hex(operands)
        elif op in (b"f", b"F", b"f*", b"S", b"B") and colour == RULE:
            count += 1
    return count


RULE = "#e3e5e8"
