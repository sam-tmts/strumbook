"""Issue #49: a compact song index, one line per song and songs only. Synthetic songs."""

import itertools
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from book_helpers import built, write_book, write_songs
from pdf_helpers import (
    STRIP_CELLS,
    Link,
    book_map,
    split_links,
    text_of,
)
from pypdf import PdfReader
from pypdf.generic import ContentStream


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


def rules_on(reader: PdfReader, page_number: int) -> int:
    """How many thin lines in the book's rule colour are filled on a page."""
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


INK, GREY, RED = "#202124", "#6b7280", "#b3261e"
BOOK_TITLE = "Zebra Crossing Carols"

SMALL = {
    "Apple Tree": "Ann Poet",
    "Apricot Song": "Ann Poet",
    "Banana Boat": "Bob Writer",
    "Cherry Pie": "Cy Singer",
    "Date Night": "Di Strummer",
    "Elderflower": "Ed Folk",
}


def library(tmp_path: Path, songs: dict[str, str]) -> Path:
    folder = write_songs(
        tmp_path / "songs",
        {
            title: f"{{title:{title}}}\n{{artist:{artist}}}\n{{key:C}}\n[C]La [G]la\n"
            for title, artist in songs.items()
        },
    )
    source = f"[sources.synthetic]\npath = '{folder}'\n"
    return write_book(tmp_path, sources=source, title=BOOK_TITLE)


def build(
    tmp_path: Path, songs: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> PdfReader:
    return built(library(tmp_path, songs), tmp_path / "book.pdf", capsys=capsys)


def many(count: int) -> dict[str, str]:
    return {f"Placeholder Song {n:03d}": "Some Artist" for n in range(1, count + 1)}


@dataclass(frozen=True)
class Row:
    page: int
    link: Link
    runs: list[Run]  # left to right

    @property
    def number(self) -> Run:
        return self.runs[-1]

    @property
    def title_runs(self) -> list[Run]:
        return [r for r in self.runs[:-1] if r.colour == INK]

    @property
    def artist_runs(self) -> list[Run]:
        return [r for r in self.runs[:-1] if r.colour == GREY]

    @property
    def title(self) -> str:
        return "".join(r.text for r in self.title_runs).strip()

    @property
    def artist(self) -> str:
        return "".join(r.text for r in self.artist_runs).strip()


def rows_on(reader: PdfReader, page: int) -> list[Row]:
    """The index rows on a page: each non-strip link with the text inside it."""
    height = float(reader.pages[page].mediabox.height)
    _, links = split_links(reader, page)
    runs = runs_on(reader, page)
    rows = []
    for link in links:
        x0, y0, x1, y1 = link.rect
        inside = [
            r
            for r in runs
            if height - y1 - 1 <= r.y <= height - y0 + 1
            and x0 - 1 <= r.x <= x1 + 1
            and not (r.colour == RED and r.bold)  # a gutter letter, not row text
        ]
        rows.append(Row(page, link, sorted(inside, key=lambda r: r.x)))
    return rows


def all_rows(reader: PdfReader) -> list[Row]:
    """Every row of the index in reading order: page, left column, then right."""
    pages = book_map(reader).pages_of("Index")
    half = float(reader.pages[0].mediabox.width) / 2
    rows: list[Row] = []
    for page in pages:
        found = rows_on(reader, page)
        found.sort(
            key=lambda r: (
                (r.link.rect[0] + r.link.rect[2]) / 2 > half,
                -r.link.rect[3],
            )
        )
        rows += found
    return rows


def title_of(row: Row) -> str:
    return row.title


def number_of(row: Row) -> int:
    return int(row.number.text)


# One line per song.


def test_each_song_is_one_row_of_title_artist_and_page_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, SMALL, capsys)
    pages = book_map(reader)
    rows = all_rows(reader)
    assert [title_of(r) for r in rows] == sorted(SMALL)
    for row in rows:
        title = title_of(row)
        assert row.title_runs
        assert {r.size for r in row.title_runs} == {12.0}
        assert row.artist == SMALL[title]
        assert all(r.size == pytest.approx(9.5, abs=0.3) for r in row.artist_runs)
        assert row.artist_runs[0].x > row.title_runs[-1].x
        assert row.number.x > row.artist_runs[-1].x
        assert row.number.text.strip() == str(pages.first_page(title) + 1)
        assert len({r.y for r in row.runs}) == 1  # one baseline
        assert row.link.target == pages.first_page(title)


def test_there_is_no_rule_between_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, SMALL, capsys)
    index = book_map(reader).first_page("Index")
    assert rules_on(reader, index) == 0


def test_rows_are_about_18pt_apart_and_the_whole_row_is_one_link(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, SMALL, capsys)
    index = book_map(reader).first_page("Index")
    rows = rows_on(reader, index)
    assert len(rows) == len(SMALL)  # one link per row, no more
    tops = sorted((r.link.rect[3] for r in rows), reverse=True)
    for above, below in itertools.pairwise(tops):
        assert above - below == pytest.approx(18, abs=1.0)
    for row in rows:
        x0, y0, x1, y1 = row.link.rect
        assert y1 - y0 >= 17.5  # easy to tap
        assert x1 - x0 > 400  # one column spans the page's text width
        assert all(x0 - 1 <= r.x <= x1 for r in row.runs)


# Letters beside songs.


MARGIN = 16 / 25.4 * 72  # the page's side margin, 16mm, in points
STRIP_DEPTH = 21 / 25.4 * 72  # the link strip's depth from the page's foot

TWO_COLUMNS = {**SMALL, **{f"Zz Filler {n:02d}": "Some Artist" for n in range(32)}}


def gutter_letters(reader: PdfReader) -> list[Run]:
    """Red bold single letters on the index pages: the index's own, not the strip's."""
    return [
        r
        for page in book_map(reader).pages_of("Index")
        for r in runs_on(reader, page)
        if r.colour == RED
        and r.bold
        and r.text.strip().isalpha()
        # the link strip lies within 21mm of the page's foot (y is down from the top)
        and r.y < float(reader.pages[page].mediabox.height) - STRIP_DEPTH
    ]


def test_a_one_column_index_has_no_letters_and_titles_start_at_the_margin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, SMALL, capsys)
    rows = all_rows(reader)
    assert len(rows) == len(SMALL)
    assert gutter_letters(reader) == []
    for row in rows:
        assert row.title_runs[0].x == pytest.approx(MARGIN, abs=1.5)


def test_each_letter_sits_in_the_gutter_beside_its_first_song_in_two_columns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, TWO_COLUMNS, capsys)
    index = book_map(reader).first_page("Index")
    letters = gutter_letters(reader)
    rows = all_rows(reader)
    assert len(rows) == len(TWO_COLUMNS)
    assert [r.text for r in letters] == ["A", "B", "C", "D", "E", "Z"]
    first_of = {}
    for row in rows:
        first_of.setdefault(title_of(row)[0], row)
    height = float(reader.pages[index].mediabox.height)
    for letter in letters:
        row = first_of[letter.text]
        _, y0, _, y1 = row.link.rect
        assert height - y1 <= letter.y <= height - y0  # beside the song, in its row
        assert letter.x < row.title_runs[0].x  # in the gutter
        assert row.title_runs[0].x - letter.x < 40  # of its own column
    assert len(rows_on(reader, index)) == len(TWO_COLUMNS)  # no row for a letter


def test_letter_headings_add_no_height(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, TWO_COLUMNS, capsys)
    rows = all_rows(reader)
    by_column: dict[int, list[float]] = {}
    for row in rows:
        by_column.setdefault(round(row.link.rect[0]), []).append(row.title_runs[0].y)
    assert len(by_column) == 2
    for ys in by_column.values():
        for above, below in itertools.pairwise(ys):
            assert below - above == pytest.approx(
                18, abs=1.0
            )  # even through new letters


@pytest.mark.parametrize(("count", "has_letters"), [(37, False), (38, True)])
def test_letters_appear_with_the_second_column_and_not_before(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], count: int, has_letters: bool
) -> None:
    songs = {
        f"{chr(65 + n // 2)}{n:02d} Song": "Some Artist" for n in range(count)
    }  # many letters, so any letter shows
    reader = build(tmp_path, songs, capsys)
    assert bool(gutter_letters(reader)) is has_letters
    assert len(all_rows(reader)) == count


# The header and the title page.


def test_the_header_is_just_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, SMALL, capsys)
    index = book_map(reader).first_page("Index")
    text = " ".join(reader.pages[index].extract_text().split())
    assert text.startswith("Index")
    assert "INDEX" not in text  # no kicker
    assert BOOK_TITLE not in text
    assert "songs" not in text
    assert not re.search(r"\b\d+ songs?\b", text)
    first_row_top = max(r.link.rect[3] for r in rows_on(reader, index))
    header = [
        r
        for r in runs_on(reader, index)
        if r.y < float(reader.pages[index].mediabox.height) - first_row_top
        and r.x < 100  # not the page number
    ]
    assert [r.text.strip() for r in header] == ["Index"]


@pytest.mark.parametrize(
    ("songs", "count"),
    [
        (SMALL, "6 songs"),
        ({"Apple Tree": "Ann Poet"}, "1 song"),
        (many(134), "134 songs"),
    ],
)
def test_the_title_page_shows_the_song_count_beside_the_edition_date(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    songs: dict[str, str],
    count: str,
) -> None:
    reader = build(tmp_path, songs, capsys)
    title_page = " ".join(reader.pages[0].extract_text().split())
    assert re.search(rf"\d{{1,2}} [A-Z][a-z]+ \d{{4}} · {count}\b", title_page)


# Songs only, and the bookmarks that stay.


def test_the_index_has_no_reference_or_credits_rows_but_their_bookmarks_remain(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, SMALL, capsys)
    pages = book_map(reader)
    assert pages.titles == ["Title", "Index", *sorted(SMALL), "Reference", "Credits"]
    index = pages.pages_of("Index")
    text = " ".join(reader.pages[n].extract_text() for n in index)
    for word in ["Reference", "Credits", "Chord shapes"]:
        assert word not in text
    targets = {row.link.target for n in index for row in rows_on(reader, n)}
    assert targets == {pages.first_page(t) for t in SMALL}
    assert len(all_rows(reader)) == len(SMALL)
    credits = next(
        i
        for i, item in enumerate(reader.outline)
        if not isinstance(item, list) and item.title == "Credits"
    )
    about = [i.title for i in reader.outline[credits + 1]]
    assert about == ["About this book"]
    for n in range(1, pages.page_count):  # Reference stays in the link strip
        strip, _ = split_links(reader, n)
        assert len(strip) == STRIP_CELLS
        assert strip[-1].target == pages.first_page("Reference")


# Links both ways.


def test_each_songs_title_and_page_number_link_back_to_its_index_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, many(134), capsys)
    pages = book_map(reader)
    row_page = {
        title_of(row): row.page for row in all_rows(reader)
    }  # which index page holds each song
    assert len(row_page) == 134
    for title in many(134):
        first = pages.first_page(title)
        _, links = split_links(reader, first)
        assert len(links) >= 2  # the title and the page number
        assert {link.target for link in links} == {row_page[title]}


def test_every_row_links_to_its_own_song_in_book_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, many(134), capsys)
    pages = book_map(reader)
    rows = all_rows(reader)
    assert [title_of(r) for r in rows] == sorted(many(134))
    assert [r.link.target for r in rows] == [
        pages.first_page(title_of(r)) for r in rows
    ]
    assert [number_of(r) for r in rows] == [r.link.target + 1 for r in rows]


# Columns.


def test_a_short_index_is_one_page_of_one_column(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, many(30), capsys)
    assert len(book_map(reader).pages_of("Index")) == 1
    assert {round(r.link.rect[0]) for r in all_rows(reader)} == {
        round(all_rows(reader)[0].link.rect[0])
    }


def test_134_songs_make_a_two_page_index_of_two_columns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, many(134), capsys)
    pages = book_map(reader).pages_of("Index")
    assert len(pages) == 2
    width = float(reader.pages[0].mediabox.width)
    first = rows_on(reader, pages[0])
    assert len({round(r.link.rect[0]) for r in first}) == 2
    for row in first:
        x0, _, x1, _ = row.link.rect
        assert 200 < x1 - x0 < width / 2  # a column, not the page


def test_the_last_pages_two_columns_are_balanced(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, many(134), capsys)
    last = book_map(reader).pages_of("Index")[-1]
    half = float(reader.pages[last].mediabox.width) / 2
    rows = rows_on(reader, last)
    left = [r for r in rows if r.link.rect[0] < half]
    right = [r for r in rows if r.link.rect[0] >= half]
    assert left
    assert right
    assert abs(len(left) - len(right)) <= 1


# Long titles and artists.


LONG = "A Very Long Song Title " * 5 + "That Never Ends"  # well over 100 characters


def test_a_long_title_is_cut_short_with_an_ellipsis_never_wrapped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert len(LONG) >= 100
    songs = {**SMALL, LONG: "Ann Poet"}
    reader = build(tmp_path, songs, capsys)
    pages = book_map(reader)
    rows = all_rows(reader)
    assert len(rows) == len(songs)
    row = next(r for r in rows if r.link.target == pages.first_page(LONG))
    assert row.title.endswith("…")
    assert LONG not in row.title
    assert row.title.startswith("A Very Long")
    assert len({r.y for r in row.runs}) == 1  # all on one baseline
    assert row.number.text.strip() == str(pages.first_page(LONG) + 1)
    _, y0, x1, y1 = row.link.rect
    assert y1 - y0 < 25  # a single line's height
    assert all(r.x < x1 for r in row.runs)
    # The full title is still on its own page and in its bookmark.
    assert LONG in pages.titles
    assert LONG in text_of(reader)


def test_a_long_artist_is_cut_short_with_an_ellipsis_never_wrapped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    artist = "Somebody Withavery Longname " * 5
    songs = {**SMALL, "Zither Song": artist.strip()}
    reader = build(tmp_path, songs, capsys)
    pages = book_map(reader)
    row = next(r for r in all_rows(reader) if title_of(r) == "Zither Song")
    assert row.title == "Zither Song"
    assert row.artist.endswith("…")
    assert len({r.y for r in row.runs}) == 1
    assert row.number.text.strip() == str(pages.first_page("Zither Song") + 1)
    assert row.link.target == pages.first_page("Zither Song")


# A long title never pushes the artist out of a narrow column.


def columns(reader: PdfReader, page: int) -> tuple[list[Row], list[Row]]:
    half = float(reader.pages[page].mediabox.width) / 2
    rows = rows_on(reader, page)
    return (
        [r for r in rows if r.link.rect[0] < half],
        [r for r in rows if r.link.rect[0] >= half],
    )


def test_a_long_title_leaves_room_for_the_artist_in_a_two_column_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:

    title = "Zz The Long And Winding Road Of Songs Again"
    assert len(title) >= 40
    songs = {**many(40), title: "Pat Whitfield Jr"}
    reader = build(tmp_path, songs, capsys)
    assert len(columns(reader, book_map(reader).first_page("Index"))[1]) > 0
    row = next(r for r in all_rows(reader) if r.title.startswith("Zz "))
    assert row.title.endswith("…")
    assert row.artist.startswith("Pat Whit")
    assert len({r.y for r in row.runs}) == 1  # still one line


def test_two_songs_with_the_same_long_title_differ_by_artist_in_the_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = "Zz The Very Long Shared Song Title Here"
    for name, artist in [("left", "Ann Poet"), ("right", "Bob Writer")]:
        write_songs(
            tmp_path / name,
            {title: f"{{title:{title}}}\n{{artist:{artist}}}\n[G]La\n"},
        )
    write_songs(
        tmp_path / "filler",
        {t: f"{{title:{t}}}\n{{artist:Some Artist}}\n[G]La\n" for t in many(40)},
    )
    sources = "".join(
        f"[sources.{n}]\npath = '{tmp_path / n}'\n" for n in ("left", "right", "filler")
    )
    book = write_book(tmp_path, sources=sources, title=BOOK_TITLE)
    reader = built(book, tmp_path / "book.pdf", capsys=capsys)
    assert len(columns(reader, book_map(reader).first_page("Index"))[1]) > 0
    rows = [r for r in all_rows(reader) if r.title.startswith("Zz ")]
    assert len(rows) == 2
    assert rows[0].artist != rows[1].artist
    assert {r.artist[:3] for r in rows} == {"Ann", "Bob"}


def test_a_short_title_and_artist_stay_whole_in_a_two_column_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = {**many(40), "Zz Short Tune": "Ann Poet"}
    reader = build(tmp_path, songs, capsys)
    row = next(r for r in all_rows(reader) if r.title.startswith("Zz "))
    assert row.title == "Zz Short Tune"
    assert row.artist == "Ann Poet"


# Where one column becomes two, and two pages become three.


def test_37_songs_are_one_column_and_38_are_two_balanced_columns_on_one_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    one = build(tmp_path / "a", many(37), capsys)
    pages = book_map(one).pages_of("Index")
    assert len(pages) == 1
    left, right = columns(one, pages[0])
    assert (len(left), len(right)) == (37, 0)
    two = build(tmp_path / "b", many(38), capsys)
    pages = book_map(two).pages_of("Index")
    assert len(pages) == 1
    left, right = columns(two, pages[0])
    assert (len(left), len(right)) == (19, 19)


def test_200_songs_take_three_index_pages_and_the_last_is_balanced(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, many(200), capsys)
    pages = book_map(reader).pages_of("Index")
    assert len(pages) == 3
    left, right = columns(reader, pages[-1])
    assert left
    assert right
    assert abs(len(left) - len(right)) <= 1
    assert len(all_rows(reader)) == 200
