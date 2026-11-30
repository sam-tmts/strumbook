"""Issue #46: compact song pages and smaller chord diagrams.

Song pages start lyrics higher, put the title and artist on one line and draw smaller
chord diagrams. Text size, line spacing and the Reference charts stay as they were. The
criteria say "about", so these tests allow a few points either way. Positions are the
baselines of real text (`runs_on`); chord diagrams are drawings, so their width is
measured from their strings (`diagram_widths`). Public-domain fixture carols and
synthetic songs only.
"""

from pathlib import Path

import pytest
from book_helpers import CAROLS, built, write_book, write_songs
from pdf_helpers import (
    book_map,
    chord_label_heights,
    diagram_widths,
    first_diagram_top,
    run_with,
    runs_on,
)
from pypdf import PdfReader

MM = 72 / 25.4

SONG = """\
{title:Compact Test}
{artist:Anon Writer}
{key:G}

First line of the first verse [D]sung
Second line of the first verse [G]sung
Third line of the first verse [C]sung

{start_of_chorus}
[C]Chorus line one for [G]all
Chorus line two for [D]all
{end_of_chorus}

[G]Second verse starts [D]here
Second verse ends [G]here
"""

CREDITED = """\
{title:Credited Test}
{artist:Anon Writer}
{composer:Some Composer}
[G]First line of the [D]verse
Second line of the [G]verse
"""

# Pages each fixture carol takes in a book built with today's layout.
PAGES_TODAY = {
    "Away In A Manger": 1,
    "Ding Dong Merrily On High": 1,
    "O Come, O Come, Emmanuel": 2,
    "O Little Town Of Bethlehem": 1,
    "The Twelve Days Of Christmas": 3,
}
LONG_SONG_LINES_TODAY = 39  # lines of a long song on its first page, today
CONTINUES_TOP_TODAY = 797.6  # the "Continues on page" baseline, from the top


def one_song_book(tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str):
    folder = write_songs(tmp_path / "songs", {"Song": body})
    source = f"[sources.mine]\npath = '{folder}'\n"
    out = tmp_path / "book.pdf"
    return built(write_book(tmp_path, sources=source), out, capsys=capsys)


def song_page(reader: PdfReader, title: str) -> int:
    return book_map(reader).first_page(title)


def lyric_runs(reader: PdfReader, page: int, size: float = 13.0):
    return [r for r in runs_on(reader, page) if r.size == size]


def baselines(reader: PdfReader, page: int) -> list[float]:
    return sorted({round(r.top, 1) for r in lyric_runs(reader, page)})


# The title block.


def test_the_title_and_artist_share_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    title = run_with(reader, page, "Compact Test")
    artist = run_with(reader, page, "Anon Writer")
    assert abs(title.top - artist.top) <= 2, (title, artist)
    assert artist.x > title.x + 100  # after the title, not under it


def test_the_title_is_about_22pt_and_the_artist_about_11pt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    assert run_with(reader, page, "Compact Test").size == pytest.approx(22, abs=1)
    assert run_with(reader, page, "Anon Writer").size == pytest.approx(11, abs=1)


def test_the_first_lyric_line_is_no_more_than_about_70pt_from_the_top(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    first = run_with(reader, page, "First line of the first")
    assert first.top <= 70, first


def test_the_first_lyric_line_is_below_the_title_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    title = run_with(reader, page, "Compact Test")
    first = run_with(reader, page, "First line of the first")
    assert first.top - title.top >= 13  # not crowded onto the title


def test_the_credit_line_stays_under_the_title_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, CREDITED)
    page = song_page(reader, "Credited Test")
    title = run_with(reader, page, "Credited Test")
    credit = run_with(reader, page, "Music: Some Composer")
    first = run_with(reader, page, "First line of the")
    assert title.top < credit.top < first.top


def test_a_continuation_page_still_says_continued_after_the_title(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(write_book(tmp_path), tmp_path / "b.pdf", capsys=capsys)
    pages = book_map(reader).pages_of("The Twelve Days Of Christmas")
    second = pages[1]
    title = run_with(reader, second, "The Twelve Days Of Christmas")
    assert any(
        r.text.startswith("(continued)") and abs(r.top - title.top) <= 2
        for r in runs_on(reader, second)
    )


# Text size, line spacing and the Chorus label are as before.


def test_body_text_is_13pt_with_17pt_between_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    first = run_with(reader, page, "First line of the first")
    second = run_with(reader, page, "Second line of the first")
    third = run_with(reader, page, "Third line of the first")
    assert first.size == second.size == third.size == 13
    assert second.top - first.top == pytest.approx(17, abs=0.7)
    assert third.top - second.top == pytest.approx(17, abs=0.7)


def test_the_chorus_label_is_on_its_own_line_above_the_chorus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    label = run_with(reader, page, "Chorus", whole=True)
    first = run_with(reader, page, "Chorus line one")
    others = [
        r for r in runs_on(reader, page) if r != label and abs(r.top - label.top) < 3
    ]
    assert not others, others
    assert 10 <= first.top - label.top <= 24


def test_sections_are_a_few_points_closer_than_before(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Today the first line of the next section is about 24.3pt below the last line
    # of the one before (17pt of line plus about 7pt); the issue asks for about 3pt less.
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    last = run_with(reader, page, "Third line of the first")
    label = run_with(reader, page, "Chorus", whole=True)
    gap = label.top - last.top
    assert 17 < gap <= 24.3 - 1.5, gap


def test_a_long_song_fits_more_lines_on_its_first_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = "\n".join(f"[G]Line {n} of a long [D]verse" for n in range(1, 90))
    reader = one_song_book(tmp_path, capsys, "{title:Long Test}\n" + lines + "\n")
    page = song_page(reader, "Long Test")
    count = len({r.top for r in lyric_runs(reader, page)})
    assert count >= LONG_SONG_LINES_TODAY + 2, count


# Chord diagrams.


def test_song_diagrams_are_about_half_todays_width(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Today each drawn diagram is 10.8mm wide in a 15mm cell; about half is 0.4 to 0.7.
    reader = one_song_book(tmp_path, capsys, SONG)
    widths = diagram_widths(reader, song_page(reader, "Compact Test"))
    assert widths, "no chord diagrams found on the song page"
    for width in widths:
        assert 10.8 * MM * 0.4 <= width <= 10.8 * MM * 0.7, width / MM


def test_the_diagram_column_is_narrower_so_the_lyrics_get_the_width(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The tuning label sits centred above the column, so where it starts shows how
    # wide the column is. Today it starts 32pt from the right margin (15mm column).
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    label = run_with(reader, page, "GCEA")
    right_edge = (
        float(reader.pages[page].mediabox.width)
        - run_with(reader, page, "Compact Test").x
    )
    assert right_edge - label.x <= 28, right_edge - label.x


def test_the_tuning_label_stays_above_the_diagrams(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    label = run_with(reader, page, "GCEA")
    assert label.top < first_diagram_top(reader, page)


def test_the_reference_charts_keep_todays_diagram_size(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(write_book(tmp_path), tmp_path / "b.pdf", capsys=capsys)
    widths = diagram_widths(reader, book_map(reader).first_page("Reference"))
    assert widths
    for width in widths:
        assert width == pytest.approx(26.02, abs=0.3)


# Pages per song.


def test_no_fixture_song_takes_more_pages_than_before(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(write_book(tmp_path), tmp_path / "b.pdf", capsys=capsys)
    pages = book_map(reader)
    assert set(PAGES_TODAY) == set(CAROLS)
    for title, before in PAGES_TODAY.items():
        assert len(pages.pages_of(title)) <= before, title


def test_a_song_just_over_a_page_today_fits_on_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Four verses of ten lines: 40 lines and three gaps, more than the 39 lines a
    # first page holds today, so it took two pages (a verse of under 17 lines never
    # splits). The compact page has room for all of it.
    verses = "\n\n".join(
        "\n".join(f"[G]Verse {v} line {n} of the [D]song" for n in range(1, 11))
        for v in range(1, 5)
    )
    reader = one_song_book(tmp_path, capsys, "{title:Just Over}\n" + verses + "\n")
    assert len(book_map(reader).pages_of("Just Over")) == 1


# Long titles: the header is shallow, so a long title keeps 22pt and the artist moves
# below it. Only a title too long for the line alone shrinks to stay on one line, and it
# never runs off the top of the page.

MIN_FROM_TOP = 8 * MM  # about 8mm of paper above the title
WORDS = "Alpha Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliet Kilo Lima"


def title_runs(reader: PdfReader, page: int, title: str):
    words = set(title.split())
    return [
        r
        for r in runs_on(reader, page)
        if r.top < 100 and set(r.text.split()) <= words | {"(continued)"}
    ]


def cap_top(run) -> float:
    """Where the tops of the capitals are, from the top of the page."""
    return run.top - 0.75 * run.size


def test_a_long_title_and_artist_keep_the_title_at_22pt_and_the_artist_below(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = "Alpha Bravo Charlie Delta Echo Foxt"  # 35 characters: fits alone at 22pt
    artist = "Anon Writer Of Many Songs"
    body = f"{{title:{title}}}\n{{artist:{artist}}}\n[G]La la [D]la\n"
    reader = one_song_book(tmp_path, capsys, body)
    page = song_page(reader, title)
    pieces = title_runs(reader, page, title)
    assert len(pieces) == 1, f"the title wrapped onto several lines: {pieces}"
    shown = pieces[0]
    assert shown.size == pytest.approx(22, abs=0.5), shown
    assert shown.top == pytest.approx(38.3, abs=1), shown  # where a short title sits
    said = run_with(reader, page, artist)
    assert shown.top < said.top < run_with(reader, page, "La la").top
    assert said.size == pytest.approx(9, abs=1)


def test_the_artist_leads_the_credit_line_when_it_moves_below_a_22pt_title(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = "Alpha Bravo Charlie Delta Echo Foxt"  # fits alone at 22pt
    artist = "Anon Writer Of Many Songs"
    body = (
        f"{{title:{title}}}\n{{artist:{artist}}}\n{{text:Some Poet}}\n[G]La la [D]la\n"
    )
    reader = one_song_book(tmp_path, capsys, body)
    page = song_page(reader, title)
    shown = title_runs(reader, page, title)[0]
    said = run_with(reader, page, artist)
    assert shown.size == pytest.approx(22, abs=0.5), shown
    line = sorted(
        (r for r in runs_on(reader, page) if abs(r.top - said.top) <= 1),
        key=lambda r: r.x,
    )
    assert shown.top < said.top
    assert "Some Poet" in " ".join(r.text for r in line), line
    assert line[0].text.startswith(artist), line


def test_a_title_that_fits_alone_keeps_22pt_whatever_the_artist(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = "Alpha Bravo Charlie Delta Echo Foxt"  # 35 characters: fits at 22pt alone
    artist = "Anon Writer Of Many Songs And Of Many Other Fine Tunes Too"
    body = f"{{title:{title}}}\n{{artist:{artist}}}\n[G]La la [D]la\n"
    reader = one_song_book(tmp_path, capsys, body)
    page = song_page(reader, title)
    pieces = title_runs(reader, page, title)
    assert [r.text for r in pieces] == [title], pieces
    assert pieces[0].size == pytest.approx(22, abs=0.5), pieces[0]


def test_a_very_long_title_stays_on_one_line_and_the_artist_drops_below_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = f"{WORDS} Mike November Oscar"  # about 90 characters
    artist = "Anon Writer Of Many Songs"
    body = f"{{title:{title}}}\n{{artist:{artist}}}\n[G]La la [D]la\n"
    reader = one_song_book(tmp_path, capsys, body)
    page = song_page(reader, title)
    pieces = title_runs(reader, page, title)
    assert [r.text for r in pieces] == [title], pieces  # whole, on one line
    assert cap_top(pieces[0]) >= MIN_FROM_TOP, pieces[0]
    said = run_with(reader, page, artist)  # one run, so the artist is not split
    first = run_with(reader, page, "La la")
    assert pieces[0].top < said.top < first.top
    assert said.size == pytest.approx(9, abs=1)


def test_an_artist_moved_down_shares_the_credit_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = f"{WORDS} Mike November Oscar"
    artist = "Anon Writer Of Many Songs"
    body = (
        f"{{title:{title}}}\n{{artist:{artist}}}\n{{text:Some Poet}}\n[G]La la [D]la\n"
    )
    reader = one_song_book(tmp_path, capsys, body)
    page = song_page(reader, title)
    said = run_with(reader, page, artist)
    line = " ".join(r.text for r in runs_on(reader, page) if abs(r.top - said.top) <= 1)
    assert "Some Poet" in line, line
    assert said.top > title_runs(reader, page, title)[0].top
    assert said.top < run_with(reader, page, "La la").top


def test_a_short_title_keeps_its_22pt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = one_song_book(tmp_path, capsys, SONG)
    page = song_page(reader, "Compact Test")
    assert run_with(reader, page, "Compact Test").size == pytest.approx(22, abs=0.5)


# Chord names: one diagram can serve several names, each on its own line.

SINGLE = "{title:One}\n[Bdim7]La [G]la\n"
SHARED = "{title:Three}\n[Bdim7]La [Ddim7]la [Fdim7]la\n"
COLUMN_LEFT = 470  # left of the diagram column, right of the lyrics


def test_a_shared_diagram_shows_each_name_on_its_own_line_at_full_size(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Names are outlined shapes, so compare how tall each line is drawn: the name of
    # a diagram of its own against each of the three names of a shared one.
    one = one_song_book(tmp_path / "one", capsys, SINGLE)
    alone = chord_label_heights(one, song_page(one, "One"), COLUMN_LEFT)
    assert len(alone) == 1, alone
    three = one_song_book(tmp_path / "three", capsys, SHARED)
    page = song_page(three, "Three")
    lines = chord_label_heights(three, page, COLUMN_LEFT)
    assert len(lines) == 3, lines
    for height in lines:
        assert height >= alone[0] * 0.8, (lines, alone)
    for width in diagram_widths(three, page):
        assert 10.8 * MM * 0.4 <= width <= 10.8 * MM * 0.7, width / MM


# The "Continues" line stays where it was, with the lyrics just above it.


def test_the_continues_line_has_not_moved_and_the_lyrics_stop_above_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = "\n".join(f"[G]Line {n} of a long [D]verse" for n in range(1, 90))
    reader = one_song_book(tmp_path, capsys, "{title:Long Test}\n" + lines + "\n")
    page = song_page(reader, "Long Test")
    continues = run_with(reader, page, "Continues on page")
    assert continues.top == pytest.approx(CONTINUES_TOP_TODAY, abs=1)
    last = max(r.top for r in lyric_runs(reader, page))
    assert continues.top - last >= 12, (continues, last)
