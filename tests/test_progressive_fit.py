"""Issue #48: the progressive fit puts each song on one page with the smallest change.

Each song tries five steps in order and keeps the first that fits on one page:

| step | text | line to line | chorus collapse |
|------|------|--------------|-----------------|
| 0    | 13pt | 17.1pt       | no              |
| 1    | 13pt | 15.0pt       | no              |
| 2    | 12pt | 13.8pt       | no              |
| 3    | 12pt | 13.8pt       | yes             |
| 4    | 11.5pt | 13.3pt     | yes             |

A song's diagram column comes first: all five steps with it, then all five without
it. A song that fits at no step goes back to step 0.

The songs are synthetic. Each is sized to land in one step with a margin of a line or
two, found by measuring the layout, and the tests read what is on the page (text size,
baseline to baseline, how many copies of a chorus are printed) rather than anything
the code records. Only `choose_fit` and the fit report are tested directly.
"""

import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from book_helpers import AWAY, DING, built, write_book, write_songs
from pdf_helpers import book_map, diagram_widths, runs_on
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream

from strumbook import book
from strumbook.book import MAX_DIAGRAMS, diagram_columns, group_diagrams

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "fit_report.py"
DOCS = ROOT / "docs"

STRIP_TOP = 805  # the link strip's text is below this, from the top of the page

# The settings of each step: text size, baseline to baseline, chorus collapse.
STEPS = {
    0: (13.0, 17.1, False),
    1: (13.0, 15.0, False),
    2: (12.0, 13.8, False),
    3: (12.0, 13.8, True),
    4: (11.5, 13.3, True),
}


def choose_fit(diagrams: int, pages: dict[tuple[int, bool], int]) -> tuple[int, bool]:
    return book.choose_fit(diagrams, pages)


# choose_fit: the order of the fit, and the diagram column.


def measured(
    with_column: list[int] | None = None, without: list[int] | None = None
) -> dict[tuple[int, bool], int]:
    """Page counts for steps 0 to 4, with and without the column."""
    pages: dict[tuple[int, bool], int] = {}
    for fits, column in ((with_column, True), (without, False)):
        if fits is not None:
            assert len(fits) == 5
            pages.update({(step, column): n for step, n in enumerate(fits)})
    return pages


def test_a_song_that_fits_at_step_0_with_its_column_keeps_both() -> None:
    pages = measured([1, 1, 1, 1, 1], [1, 1, 1, 1, 1])
    assert choose_fit(5, pages) == (0, True)


@pytest.mark.parametrize("step", [1, 2, 3, 4])
def test_the_first_step_that_fits_with_the_column_wins(step: int) -> None:
    with_column = [2] * step + [1] * (5 - step)
    assert choose_fit(5, measured(with_column, [1] * 5)) == (step, True)


def test_the_column_is_kept_through_every_step_before_it_is_dropped() -> None:
    # Fits at step 0 without the column, but only at step 4 with it: the column wins.
    pages = measured([2, 2, 2, 2, 1], [1, 1, 1, 1, 1])
    assert choose_fit(5, pages) == (4, True)


def test_the_column_is_dropped_only_when_no_step_fits_with_it() -> None:
    pages = measured([2, 2, 2, 2, 2], [2, 2, 1, 1, 1])
    assert choose_fit(5, pages) == (2, False)


@pytest.mark.parametrize("step", [0, 1, 2, 3, 4])
def test_without_the_column_the_first_step_that_fits_wins(step: int) -> None:
    without = [2] * step + [1] * (5 - step)
    assert choose_fit(5, measured([3] * 5, without)) == (step, False)


def test_a_song_that_fits_nowhere_goes_back_to_step_0_and_keeps_its_column() -> None:
    assert choose_fit(5, measured([2] * 5, [2] * 5)) == (0, True)


def test_a_song_that_fits_nowhere_keeps_its_column_at_the_most_diagrams() -> None:
    assert choose_fit(MAX_DIAGRAMS, measured([2] * 5, [3] * 5)) == (0, True)


def test_a_song_that_fits_nowhere_loses_its_column_above_the_most_diagrams() -> None:
    assert choose_fit(MAX_DIAGRAMS + 1, measured([2] * 5, [3] * 5)) == (0, False)


def test_a_song_with_many_diagrams_keeps_its_column_if_it_fits_with_it() -> None:
    pages = measured([2, 2, 2, 1, 1], [2] * 5)
    assert choose_fit(MAX_DIAGRAMS + 1, pages) == (3, True)


def test_a_song_with_many_diagrams_that_fits_without_its_column_loses_it() -> None:
    pages = measured([2] * 5, [2, 2, 1, 1, 1])
    assert choose_fit(MAX_DIAGRAMS + 4, pages) == (2, False)


def test_with_no_column_to_try_only_the_steps_without_it_apply() -> None:
    assert choose_fit(0, measured(None, [2, 1, 1, 1, 1])) == (1, False)
    assert choose_fit(7, measured(None, [1, 1, 1, 1, 1])) == (0, False)  # chords off


def test_with_no_column_to_try_a_song_that_fits_nowhere_goes_to_step_0() -> None:
    assert choose_fit(0, measured(None, [2] * 5)) == (0, False)
    assert choose_fit(3, measured(None, [3, 2, 2, 2, 2])) == (0, False)


def test_a_song_over_two_pages_counts_as_not_fitting() -> None:
    assert choose_fit(3, measured([5, 4, 3, 2, 2], [1, 1, 1, 1, 1])) == (0, False)


def test_choose_fit_returns_a_step_and_a_yes_or_no() -> None:
    step, show = choose_fit(2, measured([1] * 5))
    assert isinstance(step, int)
    assert show is True


# With only step 0 measured (the rules before the fit, as with the fit turned off):


def test_at_step_0_a_song_over_a_page_with_its_column_that_fits_without_it_drops_it() -> (
    None
):
    assert choose_fit(3, {(0, True): 2, (0, False): 1}) == (0, False)


def test_at_step_0_a_song_over_a_page_either_way_keeps_its_column() -> None:
    assert choose_fit(3, {(0, True): 2, (0, False): 2}) == (0, True)
    assert choose_fit(MAX_DIAGRAMS, {(0, True): 3, (0, False): 2}) == (0, True)


def test_at_step_0_a_song_with_many_diagrams_over_a_page_drops_its_column() -> None:
    pages = {(0, True): 2, (0, False): 2}
    assert choose_fit(MAX_DIAGRAMS + 1, pages) == (0, False)


def test_at_step_0_a_song_with_many_diagrams_that_fits_with_its_column_keeps_it() -> (
    None
):
    assert choose_fit(MAX_DIAGRAMS + 1, {(0, True): 1, (0, False): 1}) == (0, True)


def test_at_step_0_a_song_with_no_column_to_try_stays_without_one() -> None:
    assert choose_fit(0, {(0, False): 2}) == (0, False)
    assert choose_fit(5, {(0, False): 1}) == (0, False)


def test_show_diagrams_and_the_collapse_switch_are_gone() -> None:
    from dataclasses import fields

    assert not hasattr(book, "show_diagrams")  # choose_fit is the one rule
    assert "collapse_choruses" not in {f.name for f in fields(book.BookSong)}


def test_the_most_diagrams_is_12_and_one_column_holds_them() -> None:
    assert MAX_DIAGRAMS == 12
    assert [diagram_columns(n) for n in (0, 1, 12, 13)] == [0, 1, 1, 2]


# The songs. `song_text` makes verses of 8 lines, each followed after a gap by a chorus
# until `repeats` choruses are in, then `tail` lines of a last verse.


def song_text(
    title: str, verses: int, tail: int, chorus_lines: int, repeats: int
) -> str:
    chorus = (
        "{start_of_chorus}\n"
        + "\n".join(
            f"[C]Sing the chorus line {i} [G]loud" for i in range(1, chorus_lines + 1)
        )
        + "\n{end_of_chorus}\n"
    )
    parts = [f"{{title:{title}}}\n{{artist:Anon Writer}}\n"]
    placed = 0
    for v in range(1, verses + 1):
        lines = [f"[G]Verse {v} line {i} of the [D]song" for i in range(1, 9)]
        parts.append("\n".join(lines) + "\n")
        if placed < repeats:
            parts.append(chorus)
            placed += 1
    if tail:
        lines = [f"[G]Last verse line {i} of the [D]song" for i in range(1, tail + 1)]
        parts.append("\n".join(lines) + "\n")
    parts += [chorus] * (repeats - placed)
    return "\n".join(parts)


def plain_text(title: str, lines: list[str]) -> str:
    """Lines in verses of 8, with the chord names given for each line's start."""
    out = []
    for i, line in enumerate(lines, 1):
        out.append(line)
        if i % 8 == 0 and i != len(lines):
            out.append("")
    return f"{{title:{title}}}\n" + "\n".join(out) + "\n"


# Words for lines that wrap when the diagram column narrows the page, but not otherwise.
WORDS = (
    "Sing a song of sixpence a pocket full of rye four and twenty "
    "blackbirds baked in a pie and more words here"
)


def wide_lines(characters: int) -> list[str]:
    return ["[G]" + WORDS[:characters].rstrip()] * 36


# Chord names with a diagram each: more than the most diagrams are needed.
CHORDS = ["C", "D", "E", "F", "G", "A", "B", "Am", "Bm", "Dm", "Em", "Fm", "Gm", "Cm"]


def chord_lines(count: int, lines: int) -> list[str]:
    return [f"[{CHORDS[i % count]}]Line {i + 1} of the song" for i in range(lines)]


# The songs' titles, and below them the step each one is set at.
ALPHA = "Alpha Step Zero"
BRAVO = "Bravo Step One"
CHARLIE = "Charlie Step Two"
DELTA = "Delta Step Three"
ECHO = "Echo Step Four"
FOXTROT = "Foxtrot Fits Nowhere"
GOLF = "Golf Keeps Its Column"
HOTEL = "Hotel Drops Its Column"
INDIA = "India Twelve Diagrams"
JULIET = "Juliet Thirteen Diagrams"
KILO = "Kilo Thirteen Diagrams Fit"

SONGS = {
    # Verses, tail lines, chorus lines and chorus copies: each fits at its step only.
    ALPHA: song_text(ALPHA, 3, 0, 4, 3),
    BRAVO: song_text(BRAVO, 3, 4, 4, 3),
    CHARLIE: song_text(CHARLIE, 4, 5, 4, 2),
    DELTA: song_text(DELTA, 4, 4, 4, 4),
    ECHO: song_text(ECHO, 5, 1, 4, 4),
    FOXTROT: song_text(FOXTROT, 7, 0, 4, 3),
    # Lines of 83 characters wrap with the column at 13pt, not at 12pt.
    GOLF: plain_text(GOLF, wide_lines(83)),
    # Lines of 93 wrap with the column at every step, but not without it at 12pt.
    HOTEL: plain_text(HOTEL, wide_lines(93)),
    INDIA: plain_text(INDIA, chord_lines(12, 70)),
    JULIET: plain_text(JULIET, chord_lines(13, 70)),
    KILO: plain_text(KILO, chord_lines(13, 44)),
}
STEP_OF = {
    ALPHA: 0,
    BRAVO: 1,
    CHARLIE: 2,
    DELTA: 3,
    ECHO: 4,
    FOXTROT: 0,  # fits nowhere
    GOLF: 2,
    HOTEL: 2,  # a song with no repeated chorus never needs step 3, which only collapses
    INDIA: 0,  # fits nowhere
    JULIET: 0,  # fits nowhere
    KILO: 1,
}
CHORUS_COPIES = {ALPHA: 3, BRAVO: 3, CHARLIE: 2, DELTA: 4, ECHO: 4, FOXTROT: 3}
CHORUS_LINE = "Sing the chorus line 1"
NO_FIT = [FOXTROT, INDIA, JULIET]

LIBRARY_BUILD = "reference = false\ncredits = false"
_BOOKS: dict[str, tuple[PdfReader, Path]] = {}


def write_synthetic(tmp_path: Path, titles: list[str]) -> str:
    folder = write_songs(tmp_path / "synthetic", {t: SONGS[t] for t in titles})
    return f"[sources.synthetic]\npath = '{folder}'\n"


def library(tmp_path_factory, capsys) -> tuple[PdfReader, Path]:
    """Every synthetic song in one song library, built once for the whole module."""
    if "library" not in _BOOKS:
        root = tmp_path_factory.mktemp("fit-library")
        source = write_synthetic(root, list(SONGS))
        book_file = write_book(root, sources=source, build=LIBRARY_BUILD)
        out = root / "library.pdf"
        _BOOKS["library"] = (built(book_file, out, capsys=capsys), out)
    return _BOOKS["library"]


SET_LIST = [BRAVO, CHARLIE, FOXTROT, ALPHA]


def set_list(tmp_path_factory, capsys) -> tuple[PdfReader, Path]:
    """A set list (no chord diagrams by default) of four of the songs."""
    if "set-list" not in _BOOKS:
        root = tmp_path_factory.mktemp("fit-set-list")
        source = write_synthetic(root, SET_LIST)

        def one(name: str, songs: list[str]) -> str:
            listed = ", ".join(f'"synthetic:{s}"' for s in songs)
            return f'[[songs.set]]\nname = "{name}"\nsongs = [{listed}]\n'

        songs = one("Set 1", [BRAVO, CHARLIE]) + "\n" + one("Set 2", [FOXTROT, ALPHA])
        book_file = write_book(
            root, sources=source, songs=songs, book='type = "set-list"'
        )
        out = root / "set-list.pdf"
        _BOOKS["set-list"] = (built(book_file, out, capsys=capsys), out)
    return _BOOKS["set-list"]


# What is on a song's pages.


def song_runs(reader: PdfReader, title: str) -> list:
    return [r for n in book_map(reader).pages_of(title) for r in runs_on(reader, n)]


def lyrics(reader: PdfReader, title: str) -> list:
    """The lyric text of a song: not the title line, the labels, the page number or the link strip."""
    left_out = {title, "Anon Writer", "Chorus", "GCEA"}
    return [
        r
        for r in song_runs(reader, title)
        if r.text not in left_out
        and not r.text.startswith(("Continues", "(continued)", "→"))
        and not r.text.isdigit()
        and r.top < STRIP_TOP
    ]


def text_size(reader: PdfReader, title: str) -> float:
    sizes = {r.size for r in lyrics(reader, title)}
    assert len(sizes) == 1, sizes
    return sizes.pop()


def line_pitch(reader: PdfReader, title: str) -> float:
    """Baseline to baseline within a verse: the smallest step between lines."""
    first = book_map(reader).first_page(title)
    mine = lyrics(reader, title)
    tops = sorted({round(r.top, 1) for r in runs_on(reader, first) if r in mine})
    steps = [b - a for a, b in itertools.pairwise(tops) if b - a < 20]
    assert steps, tops
    return min(steps)


def chorus_copies(reader: PdfReader, title: str) -> int:
    return sum(r.text.startswith(CHORUS_LINE) for r in song_runs(reader, title))


def chorus_labels(reader: PdfReader, title: str) -> int:
    return sum(r.text == "Chorus" for r in song_runs(reader, title))


def has_column(reader: PdfReader, title: str) -> bool:
    return any(r.text == "GCEA" for r in song_runs(reader, title))


def page_count(reader: PdfReader, title: str) -> int:
    return len(book_map(reader).pages_of(title))


def assert_step(reader: PdfReader, title: str, step: int) -> None:
    """The song is set at `step`: its text size, spacing and chorus collapse say so."""
    size, pitch, collapsed = STEPS[step]
    assert text_size(reader, title) == pytest.approx(size, abs=0.05), title
    assert line_pitch(reader, title) == pytest.approx(pitch, abs=0.3), title
    if title in CHORUS_COPIES:
        copies = 1 if collapsed else CHORUS_COPIES[title]
        assert chorus_copies(reader, title) == copies, title
        assert chorus_labels(reader, title) == CHORUS_COPIES[title], title


# Acceptance: a song that fits at step 0 looks exactly as it does after #46.

# (baseline from the top of the page, size) of every piece of text on Alpha Step Zero's
# page above the link strip: the title line, the page number, the diagram column's
# heading, the lyrics and the three "Chorus" labels. Worked out from the code as #46
# left it, before the fit existed.
ALPHA_TODAY: list[tuple[float, float]] = [
    (38.3, 11.0),
    (38.3, 22.0),
    (46.9, 15.0),
    (61.7, 7.5),
    (62.5, 13.0),
    (79.7, 13.0),
    (96.8, 13.0),
    (113.9, 13.0),
    (131.1, 13.0),
    (148.2, 13.0),
    (165.3, 13.0),
    (182.5, 13.0),
    (203.8, 10.0),
    (218.9, 13.0),
    (236.1, 13.0),
    (253.2, 13.0),
    (270.3, 13.0),
    (293.6, 13.0),
    (310.8, 13.0),
    (327.9, 13.0),
    (345.0, 13.0),
    (362.2, 13.0),
    (379.3, 13.0),
    (396.4, 13.0),
    (413.6, 13.0),
    (434.8, 10.0),
    (450.0, 13.0),
    (467.2, 13.0),
    (484.3, 13.0),
    (501.4, 13.0),
    (524.7, 13.0),
    (541.9, 13.0),
    (559.0, 13.0),
    (576.1, 13.0),
    (593.3, 13.0),
    (610.4, 13.0),
    (627.5, 13.0),
    (644.7, 13.0),
    (665.9, 10.0),
    (681.1, 13.0),
    (698.3, 13.0),
    (715.4, 13.0),
    (732.5, 13.0),
]


def test_a_song_that_fits_at_step_0_is_set_as_it_was_after_46(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert page_count(reader, ALPHA) == 1
    page = book_map(reader).first_page(ALPHA)
    runs = runs_on(reader, page)
    now = sorted({(round(r.top, 1), r.size) for r in runs if r.top < 800})
    assert now == ALPHA_TODAY
    assert min(r.x for r in runs if r.size == 13) == pytest.approx(54.5, abs=0.2)


def test_a_song_at_step_0_has_13pt_text_and_17pt_between_lines(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert_step(reader, ALPHA, 0)
    assert has_column(reader, ALPHA)


# Acceptance: fixture songs that need steps 1, 2 and 3 get them, and no more.


@pytest.mark.parametrize(
    "title", [ALPHA, BRAVO, CHARLIE, DELTA, ECHO, GOLF, HOTEL, KILO]
)
def test_each_song_gets_the_step_it_needs_and_no_more(
    title: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert page_count(reader, title) == 1, title
    assert_step(reader, title, STEP_OF[title])


def test_a_song_at_step_1_keeps_13pt_and_tightens_the_spacing_to_15pt(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert text_size(reader, BRAVO) == 13
    assert line_pitch(reader, BRAVO) == pytest.approx(15.0, abs=0.3)


def test_a_song_at_step_2_drops_to_12pt_with_about_13_8pt_between_lines(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert text_size(reader, CHARLIE) == 12
    assert line_pitch(reader, CHARLIE) == pytest.approx(13.8, abs=0.3)


def test_a_song_at_step_4_is_11_5pt_with_about_13_3pt_between_lines(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert text_size(reader, ECHO) == 11.5
    assert line_pitch(reader, ECHO) == pytest.approx(13.3, abs=0.3)


def test_the_whole_song_scales_and_the_title_line_does_not(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    tops = []
    for title in (ALPHA, BRAVO, CHARLIE, DELTA, ECHO):
        page = book_map(reader).first_page(title)
        head = next(r for r in runs_on(reader, page) if r.text.startswith(title))
        artist = next(r for r in runs_on(reader, page) if r.text == "Anon Writer")
        assert head.size == pytest.approx(22, abs=0.5), title
        assert artist.size == pytest.approx(11, abs=0.5), title
        tops.append((round(head.x, 1), round(head.top, 1), round(artist.top, 1)))
    assert len(set(tops)) == 1, tops


# Acceptance: chorus collapse is never used before step 3.


@pytest.mark.parametrize("title", [ALPHA, BRAVO, CHARLIE])
def test_songs_at_steps_0_to_2_print_every_chorus_in_full(
    title: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert chorus_copies(reader, title) == CHORUS_COPIES[title]
    assert chorus_labels(reader, title) == CHORUS_COPIES[title]


@pytest.mark.parametrize("title", [DELTA, ECHO])
def test_songs_at_steps_3_and_4_print_a_repeated_chorus_once_then_markers(
    title: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert chorus_copies(reader, title) == 1
    assert chorus_labels(reader, title) == CHORUS_COPIES[title]


def test_a_song_that_fits_nowhere_prints_every_chorus_in_full(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert chorus_copies(reader, FOXTROT) == CHORUS_COPIES[FOXTROT]
    assert chorus_labels(reader, FOXTROT) == CHORUS_COPIES[FOXTROT]


# The whole song scales: the "Chorus" label and the inline chord names too.

LABEL = {ALPHA: 10.0, CHARLIE: 10 * 12 / 13, DELTA: 10 * 12 / 13, ECHO: 10 * 11.5 / 13}


@pytest.mark.parametrize("title", list(LABEL))
def test_the_chorus_label_is_10pt_times_the_size_over_13(
    title: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    labels = [r for r in song_runs(reader, title) if r.text == "Chorus"]
    assert labels, title
    for label in labels:
        assert label.size == pytest.approx(LABEL[title], abs=0.1), title


def chord_height(reader: PdfReader, title: str) -> float:
    """The height of the tallest chord name in the lyrics. Chord names are drawn
    shapes, so this reads the filled paths on the song's first page that are left of
    the diagram column and bigger than a rule."""
    page = reader.pages[book_map(reader).first_page(title)]
    height = float(page.mediabox.height)
    stream = ContentStream(page.get_contents(), reader)
    ctm, saved, path, tallest = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), [], [], 0.0
    for operands, op in stream.operations:
        if op == b"q":
            saved.append(ctm)
        elif op == b"Q":
            ctm = saved.pop()
        elif op == b"cm":
            a, b, c, d, e, f = (float(v) for v in operands)
            m = ctm
            ctm = (
                a * m[0] + b * m[2],
                a * m[1] + b * m[3],
                c * m[0] + d * m[2],
                c * m[1] + d * m[3],
                e * m[0] + f * m[2] + m[4],
                e * m[1] + f * m[3] + m[5],
            )
        elif op in (b"m", b"l", b"c", b"v", b"y"):
            x, y = float(operands[-2]), float(operands[-1])
            path.append(
                (x * ctm[0] + y * ctm[2] + ctm[4], x * ctm[1] + y * ctm[3] + ctm[5])
            )
        elif op in (b"f", b"f*", b"B", b"b"):
            xs, ys = [p[0] for p in path], [height - p[1] for p in path]
            lyric_area = path and max(xs) < COLUMN_LEFT and 50 < min(ys) < 800
            if lyric_area and max(xs) - min(xs) > 4 and max(ys) - min(ys) < 20:
                tallest = max(tallest, max(ys) - min(ys))
            path = []
        elif op == b"n":
            path = []
    return tallest


COLUMN_LEFT = 470  # left of the diagram column, right of the lyrics


@pytest.mark.parametrize(
    ("title", "size"), [(CHARLIE, 12.0), (DELTA, 12.0), (ECHO, 11.5)]
)
def test_the_inline_chord_names_scale_with_the_text(
    title: str,
    size: float,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    step_0 = chord_height(reader, ALPHA)
    assert step_0 > 5  # the chord names were found
    assert chord_height(reader, title) / step_0 == pytest.approx(size / 13, abs=0.03)


# Acceptance: no text is ever smaller than 11.5pt.


@pytest.mark.parametrize("title", list(SONGS))
def test_no_lyric_text_is_smaller_than_11_5pt(
    title: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    sizes = {r.size for r in lyrics(reader, title)}
    assert sizes, title
    assert min(sizes) >= 11.5 - 0.05, (title, sizes)


# Acceptance: a song that fits at no step is set at step 0 over two pages.


@pytest.mark.parametrize("title", NO_FIT)
def test_a_song_that_fits_nowhere_is_set_at_step_0_over_two_pages(
    title: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert page_count(reader, title) == 2
    assert text_size(reader, title) == 13
    assert line_pitch(reader, title) == pytest.approx(17.1, abs=0.3)


# The diagram column: tried first at every step, dropped only if none fits with it.


def test_the_column_stays_at_a_higher_step_rather_than_go_at_step_0(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    # Without its column Golf fits at step 0; with it, its lines wrap until 12pt.
    reader, _ = library(tmp_path_factory, capsys)
    assert has_column(reader, GOLF)
    assert text_size(reader, GOLF) == 12
    assert len({round(r.top, 1) for r in lyrics(reader, GOLF)}) == 36  # none wrapped


def test_a_song_that_fits_at_no_step_with_its_column_loses_it_to_fit_without(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    # Hotel's lines wrap with the column at every step, so it has to lose it.
    reader, _ = library(tmp_path_factory, capsys)
    assert not has_column(reader, HOTEL)
    assert page_count(reader, HOTEL) == 1
    assert text_size(reader, HOTEL) in (12.0, 11.5)
    assert len({round(r.top, 1) for r in lyrics(reader, HOTEL)}) == 36  # none wrapped


def test_twelve_diagrams_that_fit_nowhere_keep_their_column_on_both_pages(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert len(group_diagrams(CHORDS[:12])) == 12
    for number in book_map(reader).pages_of(INDIA):
        assert len(diagram_widths(reader, number)) == 12


def test_thirteen_diagrams_that_fit_nowhere_lose_their_column(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert len(group_diagrams(CHORDS[:13])) == 13 > MAX_DIAGRAMS
    assert not has_column(reader, JULIET)
    for number in book_map(reader).pages_of(JULIET):
        assert diagram_widths(reader, number) == []


def test_thirteen_diagrams_keep_their_column_when_the_song_fits_with_it(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = library(tmp_path_factory, capsys)
    assert has_column(reader, KILO)
    assert len(diagram_widths(reader, book_map(reader).first_page(KILO))) == 13


# Every kind of book: a set list leaves its diagrams off, so only the steps apply.


def test_a_set_list_fits_its_songs_too(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, _ = set_list(tmp_path_factory, capsys)
    for title in SET_LIST:
        assert not has_column(reader, title)
        assert_step(reader, title, STEP_OF[title])
    assert page_count(reader, BRAVO) == page_count(reader, CHARLIE) == 1
    assert page_count(reader, FOXTROT) == 2


def test_a_song_library_with_chords_off_fits_its_songs_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = write_synthetic(tmp_path, [BRAVO, CHARLIE, FOXTROT])
    book_file = write_book(
        tmp_path, sources=source, build=f"{LIBRARY_BUILD}\nchords = false"
    )
    reader = built(book_file, tmp_path / "off.pdf", capsys=capsys)
    for title in (BRAVO, CHARLIE, FOXTROT):
        assert not has_column(reader, title)
        assert_step(reader, title, STEP_OF[title])


# The fit report.


def fit_report(path: Path) -> list[str]:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(path)],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return result.stdout.splitlines()


def fit_lines(steps: list[tuple[str, int]]) -> list[str]:
    """The report's Fit block, for songs (title, step) listed in book order."""
    counts = [sum(1 for _, s in steps if s == n) for n in range(5)]
    past = [f"  {t}: step {s}" for t, s in steps if s > 0]
    return [
        "Fit:",
        *[f"  step {n}: {c}" for n, c in enumerate(counts)],
        "Past step 0:" if past else "Past step 0: none",
        *past,
    ]


def in_book_order(reader: PdfReader, titles: list[str]) -> list[tuple[str, int]]:
    order = book_map(reader).titles
    return [(t, STEP_OF[t]) for t in sorted(titles, key=order.index)]


def test_the_report_counts_songs_at_each_step_and_names_those_past_step_0(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, out = library(tmp_path_factory, capsys)
    lines = fit_report(out)
    assert "Songs: 11" in lines
    expected = fit_lines(in_book_order(reader, list(SONGS)))
    assert lines[lines.index("Fit:") :] == expected
    assert expected[1:6] == [
        "  step 0: 4",
        "  step 1: 2",
        "  step 2: 3",
        "  step 3: 1",
        "  step 4: 1",
    ]


def test_the_fit_lines_come_after_the_existing_page_lines(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = library(tmp_path_factory, capsys)
    lines = fit_report(out)
    over = lines.index("Over one page:")
    assert lines[0].startswith("Pages: ")
    assert lines[2] == "Songs: 11"
    assert lines.index("Fit:") > over
    # The songs over one page are listed, then the fit block.
    assert lines[over + 1 : lines.index("Fit:")] == [
        "  Foxtrot Fits Nowhere: 2 pages",
        "  India Twelve Diagrams: 2 pages",
        "  Juliet Thirteen Diagrams: 2 pages",
    ]


def test_the_report_agrees_with_what_is_on_the_pages(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    reader, out = library(tmp_path_factory, capsys)
    lines = fit_report(out)
    for title in (ALPHA, BRAVO, CHARLIE, DELTA, ECHO):
        assert_step(reader, title, STEP_OF[title])
        if STEP_OF[title] > 0:
            assert f"  {title}: step {STEP_OF[title]}" in lines


def test_a_song_that_fits_nowhere_counts_as_step_0_in_the_report(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = library(tmp_path_factory, capsys)
    lines = fit_report(out)
    assert not any(line.startswith(f"  {t}: step") for t in NO_FIT for line in lines)


def test_a_book_with_every_song_at_step_0_says_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = write_synthetic(tmp_path, [ALPHA, FOXTROT])
    out = tmp_path / "zero.pdf"
    built(write_book(tmp_path, sources=source, build=LIBRARY_BUILD), out, capsys=capsys)
    lines = fit_report(out)
    assert lines[lines.index("Fit:") :] == [
        "Fit:",
        "  step 0: 2",
        "  step 1: 0",
        "  step 2: 0",
        "  step 3: 0",
        "  step 4: 0",
        "Past step 0: none",
    ]


def test_the_report_of_a_set_list_counts_its_songs_only(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out = set_list(tmp_path_factory, capsys)
    lines = fit_report(out)
    assert "Songs: 4" in lines
    assert lines[lines.index("Fit:") :] == [
        "Fit:",
        "  step 0: 2",
        "  step 1: 1",
        "  step 2: 1",
        "  step 3: 0",
        "  step 4: 0",
        "Past step 0:",
        f"  {BRAVO}: step 1",
        f"  {CHARLIE}: step 2",
    ]


def test_the_fixture_carols_report_emmanuel_at_step_1_and_the_rest_at_step_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "carols.pdf"
    built(write_book(tmp_path), out, capsys=capsys)
    lines = fit_report(out)
    assert lines[lines.index("Fit:") :] == [
        "Fit:",
        "  step 0: 4",
        "  step 1: 1",
        "  step 2: 0",
        "  step 3: 0",
        "  step 4: 0",
        "Past step 0:",
        "  O Come, O Come, Emmanuel: step 1",
    ]
    # Only the Twelve Days still runs over a page.
    assert "  The Twelve Days Of Christmas: 3 pages" in lines
    assert "  O Come, O Come, Emmanuel: 2 pages" not in lines


def rewritten(src: Path, dst: Path, record: list[int] | None, capsys=None) -> Path:
    """Copy a built book without its `fit.json` record (as a book built before #48 is),
    or with `record` in its place."""
    writer = PdfWriter(clone_from=src)
    del writer._root_object["/Names"]["/EmbeddedFiles"]
    writer._root_object.pop("/AF", None)
    if record is not None:
        writer.add_attachment("fit.json", json.dumps(record).encode())
    with open(dst, "wb") as f:
        writer.write(f)
    return dst


def two_carols(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    songs = f'pick = ["{AWAY}", "{DING}"]'
    out = tmp_path / "two.pdf"
    built(write_book(tmp_path, songs=songs, build=LIBRARY_BUILD), out, capsys=capsys)
    assert "fit.json" in PdfReader(out).attachments  # the record the tests below edit
    return out


def test_a_book_made_before_the_fit_still_gets_its_page_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    old = rewritten(two_carols(tmp_path, capsys), tmp_path / "old.pdf", None)
    assert "fit.json" not in PdfReader(old).attachments
    lines = fit_report(old)
    assert lines[0].startswith("Pages: ")
    assert "Songs: 2" in lines
    assert "  1 page: 2" in lines
    assert "Over one page: none" in lines
    assert lines[-1] == "Fit: not recorded"
    assert "Fit:" not in lines
    assert not any(line.startswith("  step ") for line in lines)


def test_a_record_for_a_different_number_of_songs_is_called_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    odd = rewritten(two_carols(tmp_path, capsys), tmp_path / "odd.pdf", [0, 1, 0])
    lines = fit_report(odd)
    assert lines[-1] == "Fit: recorded for 3 songs, but the book has 2"
    assert "Songs: 2" in lines
    assert not any(line.startswith("  step ") for line in lines)


def test_a_step_the_report_does_not_know_yet_is_counted_not_dropped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = rewritten(two_carols(tmp_path, capsys), tmp_path / "five.pdf", [0, 5])
    lines = fit_report(out)
    assert lines[lines.index("Fit:") :] == [
        "Fit:",
        "  step 0: 1",
        "  step 1: 0",
        "  step 2: 0",
        "  step 3: 0",
        "  step 4: 0",
        "  step 5: 1",
        "Past step 0:",
        "  Ding Dong Merrily On High: step 5",
    ]


def test_the_count_lines_run_up_to_the_highest_step_present(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = rewritten(two_carols(tmp_path, capsys), tmp_path / "seven.pdf", [7, 0])
    lines = fit_report(out)
    counts = [line for line in lines if line.startswith("  step ")]
    assert counts == [f"  step {n}: {int(n == 0)}" for n in range(7)] + ["  step 7: 1"]
    assert lines[-1] == "  Away In A Manger: step 7"


# docs/layout.md: the fit's section and its value table (test_layout_docs.py checks
# every row of the table against the code).

LAYOUT = (DOCS / "layout.md").read_text(encoding="utf-8")


def section(heading: str) -> str:
    match = re.search(rf"^#+ {re.escape(heading)}\s*$", LAYOUT, re.MULTILINE)
    assert match, f"docs/layout.md has no section {heading!r}"
    rest = LAYOUT[match.end() :]
    following = re.search(r"^#{1,3} ", rest, re.MULTILINE)
    return rest[: following.start()] if following else rest


def test_layout_doc_has_a_section_on_fitting_a_song_on_one_page() -> None:
    text = section("Fitting a song on one page")
    assert "#48" in text
    assert "0004" in text  # links ADR-0004
    assert "11.5pt" in text  # the smallest text, which no step goes below


def test_layout_doc_no_longer_says_the_fit_is_not_covered_yet() -> None:
    assert "the progressive fit" not in LAYOUT.split("## Every page")[0]


def test_layout_doc_tables_the_fits_values() -> None:
    wanted = {
        "body-size": "13pt",
        "small-size": "12pt",
        "smallest-size": "11.5pt",
        "body-leading": "0.65em",
        "tight-leading": "0.485em",
        "MAX_DIAGRAMS": "12",
    }
    for name, value in wanted.items():
        row = re.search(rf"^\| `{name}` \|[^|]*\|([^|]*)\|", LAYOUT, re.MULTILINE)
        assert row, f"docs/layout.md has no row for `{name}`"
        assert f"`{value}`" in row[1], (name, row[1])


def test_architecture_doc_links_to_the_layout_doc_and_the_adr_for_the_fit() -> None:
    text = (DOCS / "architecture.md").read_text(encoding="utf-8")
    assert "layout.md" in text
    assert "0004" in text
