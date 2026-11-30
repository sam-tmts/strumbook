"""Issue #45: `scripts/fit_report.py` reads a built book and reports pages per song.

The expected numbers come from the book's bookmarks through `book_map`, never from
figures written into the tests. Public-domain fixture carols only.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from book_helpers import (
    AWAY,
    BETHLEHEM,
    CAROLS,
    DING,
    EMMANUEL,
    TWELVE,
    built,
    write_book,
    write_songs,
)
from pdf_helpers import FIXTURES, book_map
from pypdf import PdfReader

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "fit_report.py"
NOT_SONGS = {"Title", "Index", "Running order", "Reference", "Credits"}

DING_T = "Ding Dong Merrily On High"
TWELVE_T = "The Twelve Days Of Christmas"


def report(*args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )


def page_lines(stdout: str) -> list[str]:
    """The report's page lines: what it said before #48 added the fit's lines."""
    lines = stdout.splitlines()
    fit = [n for n, line in enumerate(lines) if line.startswith("Fit:")]
    return lines[: fit[0]] if fit else lines


def expected_report(reader: PdfReader, songs: list[str]) -> list[str]:
    """The report's lines, worked out from the bookmarks and the known song titles."""
    pages = book_map(reader)
    sizes = {title: len(pages.pages_of(title)) for title in songs}
    index = len(pages.pages_of("Index")) if "Index" in pages.titles else 0
    lines = [
        f"Pages: {pages.page_count}",
        f"Index pages: {index}",
        f"Songs: {len(songs)}",
        f"  1 page: {sum(1 for n in sizes.values() if n == 1)}",
        f"  2 pages: {sum(1 for n in sizes.values() if n == 2)}",
        f"  3 or more pages: {sum(1 for n in sizes.values() if n >= 3)}",
    ]
    over = [f"  {t}: {n} pages" for t, n in sizes.items() if n > 1]
    return (
        [*lines, "Over one page:", *over] if over else [*lines, "Over one page: none"]
    )


def sets(first: list[str], second: list[str], spares: list[str]) -> str:
    def one(name: str, songs: list[str]) -> str:
        listed = ", ".join(f'"{s}"' for s in songs)
        return f'[[songs.set]]\nname = "{name}"\nsongs = [{listed}]\n'

    listed = ", ".join(f'"{s}"' for s in spares)
    return f"spares = [{listed}]\n\n{one('Set 1', first)}\n{one('Set 2', second)}"


# The new fixture songs.


def test_the_twelve_days_runs_over_a_page_at_every_step_but_emmanuel_does_not(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(write_book(tmp_path), tmp_path / "book.pdf", capsys=capsys)
    pages = book_map(reader)
    assert len(pages.pages_of(TWELVE_T)) >= 2
    # Emmanuel ran over a page too, until the progressive fit (#48) found room for it.
    assert len(pages.pages_of("O Come, O Come, Emmanuel")) == 1


def test_ding_dong_repeats_its_chorus_word_for_word_several_times() -> None:
    text = (FIXTURES / f"{DING_T}.cho").read_text(encoding="utf-8")
    blocks = re.findall(r"\{start_of_chorus\}.*?\{end_of_chorus\}", text, re.DOTALL)
    assert len(blocks) >= 3
    assert len(set(blocks)) == 1  # identical, chords and all


# The report on the fixture carols.


def test_the_totals_match_the_built_carol_book(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "carols.pdf"
    reader = built(write_book(tmp_path), out, capsys=capsys)
    result = report(out)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert page_lines(result.stdout) == expected_report(reader, CAROLS)


def test_songs_over_one_page_are_listed_with_their_page_counts_in_book_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "carols.pdf"
    reader = built(write_book(tmp_path), out, capsys=capsys)
    pages = book_map(reader)
    lines = page_lines(report(out).stdout)
    heading = lines.index("Over one page:")
    listed = lines[heading + 1 :]
    assert listed  # the fixtures include songs that run over
    assert f"  {TWELVE_T}: {len(pages.pages_of(TWELVE_T))} pages" in listed
    names = [line.split(":")[0].strip() for line in listed]
    assert names == sorted(names, key=pages.titles.index)  # book order
    assert DING_T not in names  # one page
    assert CAROLS[0] not in names  # Away In A Manger: one page


def test_a_book_with_no_song_over_a_page_says_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "short.pdf"
    book = write_book(tmp_path, songs=f'pick = ["{AWAY}", "{DING}"]')
    reader = built(book, out, capsys=capsys)
    result = report(out)
    assert result.returncode == 0, result.stderr
    lines = page_lines(result.stdout)
    assert lines == expected_report(reader, [CAROLS[0], DING_T])
    assert lines[-1] == "Over one page: none"
    assert "Over one page:" not in lines


# Set-list books: break pages and the running order are not songs.


def test_set_break_pages_are_not_counted_as_songs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = sets([AWAY, TWELVE], [EMMANUEL, DING], [BETHLEHEM])
    book = write_book(tmp_path, songs=songs, book='type = "set-list"')
    out = tmp_path / "gig.pdf"
    reader = built(book, out, capsys=capsys)
    titles = book_map(reader).titles
    assert {"Set 1", "Set 2", "Spares and encores"} <= set(titles)
    played = [t for t in titles if t not in NOT_SONGS | {"Set 1", "Set 2"}]
    played.remove("Spares and encores")
    assert len(played) == 5
    result = report(out)
    assert result.returncode == 0, result.stderr
    lines = page_lines(result.stdout)
    assert lines == expected_report(reader, played)
    assert "Songs: 5" in lines
    assert not any("Set 1" in line or "Running order" in line for line in lines)


def test_a_set_list_with_an_index_reports_the_index_pages(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = sets([AWAY, TWELVE], [EMMANUEL], [DING])
    book = write_book(
        tmp_path, songs=songs, book='type = "set-list"', build="index = true"
    )
    out = tmp_path / "gig.pdf"
    reader = built(book, out, capsys=capsys)
    pages = book_map(reader)
    assert "Index" in pages.titles
    played = [
        t
        for t in pages.titles
        if t not in NOT_SONGS | {"Set 1", "Set 2", "Spares and encores"}
    ]
    assert len(played) == 4
    assert page_lines(report(out).stdout) == expected_report(reader, played)


def test_a_set_list_with_the_link_strip_on_does_not_count_set_breaks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = sets([AWAY, TWELVE], [EMMANUEL, DING], [BETHLEHEM])
    book = write_book(
        tmp_path,
        songs=songs,
        book='type = "set-list"',
        build="index = true\nnavigation = true",
    )
    out = tmp_path / "gig.pdf"
    reader = built(book, out, capsys=capsys)
    titles = book_map(reader).titles
    played = [
        t
        for t in titles
        if t not in NOT_SONGS | {"Set 1", "Set 2", "Spares and encores"}
    ]
    assert len(played) == 5
    lines = page_lines(report(out).stdout)
    assert "Songs: 5" in lines
    assert lines == expected_report(reader, played)


# Books with many songs, and song libraries with no index.


def placeholder_library(tmp_path: Path, count: int) -> tuple[str, list[str]]:
    titles = [f"Placeholder Song {n:03d}" for n in range(1, count + 1)]
    folder = write_songs(
        tmp_path / "songs",
        {
            t: f"{{title:{t}}}\n{{key:C}}\n[C]La la la [G]la la la [C]la\n"
            for t in titles
        },
    )
    source = f"[sources.synthetic]\npath = '{folder}'\n"
    return source, titles


def test_a_full_contents_page_counts_every_song(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, titles = placeholder_library(tmp_path, 120)
    out = tmp_path / "many.pdf"
    reader = built(write_book(tmp_path, sources=source), out, capsys=capsys)
    pages = book_map(reader)
    assert len(pages.pages_of("Index")) >= 2  # the index fills page after page
    result = report(out)
    assert result.returncode == 0, result.stderr
    lines = page_lines(result.stdout)
    assert "Songs: 120" in lines
    assert lines == expected_report(reader, titles)


def test_a_song_library_with_the_index_off_still_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "plain.pdf"
    book = write_book(tmp_path, build="index = false")
    reader = built(book, out, capsys=capsys)
    pages = book_map(reader)
    assert "Index" not in pages.titles
    assert "Running order" not in pages.titles
    result = report(out)
    assert result.returncode == 0, result.stderr
    lines = page_lines(result.stdout)
    assert "Songs: 5" in lines
    assert "Index pages: 0" in lines
    assert lines == expected_report(reader, CAROLS)
    assert len(pages.pages_of(TWELVE_T)) >= 2
    assert f"  {TWELVE_T}: {len(pages.pages_of(TWELVE_T))} pages" in lines


# Bad input.


def check_friendly_error(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert result.stdout == ""
    lines = result.stderr.splitlines()
    assert len(lines) == 1, result.stderr
    assert lines[0].startswith("error: ")


def test_no_argument_is_a_friendly_error() -> None:
    check_friendly_error(report())


def test_a_missing_file_is_a_friendly_error_naming_it(tmp_path: Path) -> None:
    missing = tmp_path / "nowhere.pdf"
    result = report(missing)
    check_friendly_error(result)
    assert "nowhere.pdf" in result.stderr


def test_a_file_that_is_not_a_pdf_is_a_friendly_error(tmp_path: Path) -> None:
    not_pdf = tmp_path / "notes.pdf"
    not_pdf.write_text("These are not the pages you are looking for.\n")
    result = report(not_pdf)
    check_friendly_error(result)
    assert "notes.pdf" in result.stderr


# `make fit-report`.

needs_make = pytest.mark.skipif(shutil.which("make") is None, reason="make not found")


@needs_make
def test_make_fit_report_without_a_book_says_how_to_call_it() -> None:
    result = subprocess.run(
        ["make", "-s", "fit-report"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "BOOK=" in result.stdout + result.stderr


@needs_make
def test_make_fit_report_prints_the_same_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "carols.pdf"
    built(write_book(tmp_path), out, capsys=capsys)
    result = subprocess.run(
        ["make", "-s", "fit-report", f"BOOK={out}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == report(out).stdout
