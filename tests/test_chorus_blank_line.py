"""Issue #59: a blank line inside a chorus doesn't split it in two.

A chorus is one block from {start_of_chorus} to {end_of_chorus}. A blank line inside
it is kept as one empty line (`()`), shown as a small gap on the page. Blank lines
just inside either brace give none, and outside choruses a blank line still ends a
verse. Songs are synthetic.
"""

import re
from pathlib import Path

import pytest
from pdf_helpers import book_map, run_with, runs_on
from pypdf import PdfReader
from test_chorus_collapse import collapsed_pdf, flat, write_song

from strumbook.chordpro import Segment, read_song
from strumbook.cli import main

TWO_PART = """{title: Two Part}

[C]Verse line

{start_of_chorus}
[G]First half of the chorus

[F]Second half of the chorus
{end_of_chorus}
"""


def parse(tmp_path: Path, text: str) -> tuple:
    path = tmp_path / "s.cho"
    path.write_text(text, encoding="utf-8")
    return read_song(path).blocks


def chorus_text(*lines: str) -> str:
    return "{start_of_chorus}\n" + "\n".join(lines) + "\n{end_of_chorus}\n"


def build(folder: Path, out: Path) -> PdfReader:
    assert main([str(folder), str(out)]) == 0
    return PdfReader(out)


def one_song_folder(tmp_path: Path, title: str, body: str) -> Path:
    folder = tmp_path / "songs"
    folder.mkdir()
    (folder / "s.cho").write_text(f"{{title:{title}}}\n{body}", encoding="utf-8")
    return folder


# The parser


def test_a_chorus_with_a_blank_line_inside_is_one_chorus_block(tmp_path: Path) -> None:
    blocks = parse(tmp_path, TWO_PART)
    assert [b.chorus for b in blocks] == [False, True]


def test_the_chorus_keeps_both_halves_with_one_empty_line_between(
    tmp_path: Path,
) -> None:
    chorus = parse(tmp_path, TWO_PART)[1]
    assert chorus.lines == (
        (Segment("G", "First half of the chorus"),),
        (),
        (Segment("F", "Second half of the chorus"),),
    )


def test_several_blank_lines_in_a_row_inside_a_chorus_give_one_empty_line(
    tmp_path: Path,
) -> None:
    body = "{start_of_chorus}\nOne\n\n\n   \n\nTwo\n{end_of_chorus}\n"
    (chorus,) = parse(tmp_path, body)
    assert chorus.chorus
    assert [len(line) for line in chorus.lines] == [1, 0, 1]


def test_blank_lines_just_inside_the_braces_give_no_empty_line(tmp_path: Path) -> None:
    body = "{start_of_chorus}\n\n\nOne\n\nTwo\n\n\n{end_of_chorus}\n"
    (chorus,) = parse(tmp_path, body)
    assert [len(line) for line in chorus.lines] == [1, 0, 1]


def test_a_chorus_with_only_blank_lines_gives_no_block(tmp_path: Path) -> None:
    assert parse(tmp_path, "{start_of_chorus}\n\n\n{end_of_chorus}\n") == ()


def test_short_directive_names_work_too(tmp_path: Path) -> None:
    (chorus,) = parse(tmp_path, "{soc}\nOne\n\nTwo\n{eoc}\n")
    assert chorus.chorus
    assert [len(line) for line in chorus.lines] == [1, 0, 1]


def test_a_chorus_without_blank_lines_has_no_empty_line(tmp_path: Path) -> None:
    (chorus,) = parse(tmp_path, chorus_text("One", "Two"))
    assert [len(line) for line in chorus.lines] == [1, 1]


def test_a_blank_line_after_the_chorus_still_separates_it_from_the_next_verse(
    tmp_path: Path,
) -> None:
    body = chorus_text("One", "", "Two") + "\nVerse after\n"
    blocks = parse(tmp_path, body)
    assert [b.chorus for b in blocks] == [True, False]
    assert [len(line) for line in blocks[1].lines] == [1]


def test_a_blank_line_still_ends_a_verse(tmp_path: Path) -> None:
    blocks = parse(tmp_path, "Verse one a\nVerse one b\n\nVerse two\n")
    assert [b.chorus for b in blocks] == [False, False]
    assert [len(b.lines) for b in blocks] == [2, 1]
    assert all(len(line) == 1 for b in blocks for line in b.lines)


def test_a_blank_line_inside_a_verse_block_still_ends_it(tmp_path: Path) -> None:
    body = "{start_of_verse}\nOne\n\nTwo\n{end_of_verse}\n"
    blocks = parse(tmp_path, body)
    assert [b.chorus for b in blocks] == [False, False]
    assert [len(b.lines) for b in blocks] == [1, 1]


def test_a_verse_before_a_chorus_with_a_blank_line_is_unchanged(
    tmp_path: Path,
) -> None:
    blocks = parse(tmp_path, TWO_PART)
    assert len(blocks[0].lines) == 1
    assert not blocks[0].chorus


# Chorus repeats, as a whole


def repeats(tmp_path: Path, body: str) -> list[bool]:
    from strumbook.book import chorus_repeats

    return chorus_repeats(parse(tmp_path, "{title:Synthetic}\n" + body))


def test_an_exact_repeat_of_a_chorus_with_a_blank_line_is_one_repeat(
    tmp_path: Path,
) -> None:
    same = chorus_text("[G]Sing a song", "", "[D]Sing it again")
    assert repeats(tmp_path, f"{same}\n[C]Verse\n\n{same}") == [False, False, True]


def test_a_repeat_that_differs_in_the_first_half_is_not_a_repeat(
    tmp_path: Path,
) -> None:
    a = chorus_text("[G]Sing a song", "", "[D]Sing it again")
    b = chorus_text("[G]Sing a tune", "", "[D]Sing it again")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, False]


def test_a_repeat_that_differs_in_the_second_half_is_not_a_repeat(
    tmp_path: Path,
) -> None:
    a = chorus_text("[G]Sing a song", "", "[D]Sing it again")
    b = chorus_text("[G]Sing a song", "", "[D]Sing it twice")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, False]


def test_a_chorus_with_the_blank_line_removed_is_still_a_repeat(
    tmp_path: Path,
) -> None:
    a = chorus_text("[G]Sing a song", "", "[D]Sing it again")
    b = chorus_text("[G]Sing a song", "[D]Sing it again")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, True]


def test_a_chorus_with_a_blank_line_added_is_still_a_repeat(tmp_path: Path) -> None:
    a = chorus_text("[G]Sing a song", "[D]Sing it again")
    b = chorus_text("[G]Sing a song", "", "[D]Sing it again")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, True]


def test_a_chorus_with_the_blank_line_elsewhere_is_still_a_repeat(
    tmp_path: Path,
) -> None:
    a = chorus_text("[G]One", "[C]Two", "", "[D]Three")
    b = chorus_text("[G]One", "", "[C]Two", "[D]Three")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, True]


def test_blank_lines_do_not_hide_a_difference_in_the_words(tmp_path: Path) -> None:
    a = chorus_text("[G]One", "", "[C]Two", "[D]Three")
    b = chorus_text("[G]One", "[C]Two", "", "[D]Tree")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, False]


def test_extra_blank_lines_in_a_repeat_still_make_it_a_repeat(tmp_path: Path) -> None:
    a = chorus_text("[G]Sing a song", "", "[D]Sing it again")
    b = chorus_text("[G]Sing a song", "", "", "", "[D]Sing it again")
    assert repeats(tmp_path, f"{a}\n{b}") == [False, True]


# Lines of filler that take each song to step 3 or 4 (see test_chorus_collapse.py).
SPLIT_PAD = 42
HALF_PAD = 42


def test_an_exact_repeat_gives_one_marker_not_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    same = chorus_text("[G]Sing a Zorbo", "", "[D]Sing a Wombat")
    write_song(
        tmp_path / "songs",
        "Split Refrain",
        f"[G]Verse one\n\n{same}\n[G]Verse two\n\n{same}",
        SPLIT_PAD,
    )
    reader = collapsed_pdf(
        tmp_path / "songs", tmp_path / "b.pdf", capsys, "Split Refrain"
    )
    text = flat([reader.pages[n] for n in book_map(reader).pages_of("Split Refrain")])
    assert text.count("Zorbo") == 1
    assert text.count("Wombat") == 1
    assert text.count("Chorus") == 2  # the first chorus's label and one marker


def test_a_repeat_that_differs_in_one_half_stays_in_full_in_the_pdf(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = chorus_text("[G]Sing a Zorbo", "", "[D]Sing a Wombat")
    third = chorus_text("[G]Sing a Zorbo", "", "[D]Sing a Quokka")
    write_song(
        tmp_path / "songs", "Half Change", f"{first}\n[G]Verse\n\n{third}", HALF_PAD
    )
    reader = collapsed_pdf(
        tmp_path / "songs", tmp_path / "b.pdf", capsys, "Half Change"
    )
    text = flat([reader.pages[n] for n in book_map(reader).pages_of("Half Change")])
    assert text.count("Zorbo") == 2
    assert text.count("Chorus") == 2


# The PDF


def song_pages(reader: PdfReader, title: str) -> range:
    return book_map(reader).pages_of(title)


def test_the_issues_song_prints_one_chorus_label(tmp_path: Path) -> None:
    folder = tmp_path / "songs"
    folder.mkdir()
    (folder / "two-part.cho").write_text(TWO_PART, encoding="utf-8")
    reader = build(folder, tmp_path / "b.pdf")
    text = " ".join(
        re.sub(r"\s+", " ", reader.pages[n].extract_text())
        for n in song_pages(reader, "Two Part")
    )
    assert "First half of the chorus" in text
    assert "Second half of the chorus" in text
    assert text.count("Chorus") == 1


def test_a_blank_line_in_a_chorus_shows_as_a_gap_under_the_one_label(
    tmp_path: Path,
) -> None:
    body = (
        "Verse words\n\n"
        + chorus_text("Alpha line", "Bravo line", "", "Charlie line", "Delta line")
        + "\nLast verse\n"
    )
    folder = one_song_folder(tmp_path, "Gap Song", body)
    reader = build(folder, tmp_path / "b.pdf")
    (page,) = song_pages(reader, "Gap Song")
    label = run_with(reader, page, "Chorus", whole=True)  # exactly one label
    alpha, bravo, charlie, delta = (
        run_with(reader, page, f"{w} line").top
        for w in ("Alpha", "Bravo", "Charlie", "Delta")
    )
    ordinary = bravo - alpha
    assert ordinary > 0
    assert delta - charlie == pytest.approx(ordinary, abs=0.5)
    assert charlie - bravo >= ordinary + 4
    assert label.top < alpha  # the label is above the whole chorus
    assert sum(r.text == "Chorus" for r in runs_on(reader, page)) == 1


def test_repeated_blank_lines_in_a_chorus_give_the_same_gap_as_one(
    tmp_path: Path,
) -> None:
    def gap(name: str, blanks: str) -> float:
        body = chorus_text("Alpha line", blanks + "Bravo line")
        folder = tmp_path / name
        folder.mkdir()
        (folder / "s.cho").write_text(f"{{title:{name}}}\n{body}", encoding="utf-8")
        reader = build(folder, tmp_path / f"{name}.pdf")
        (page,) = song_pages(reader, name)
        return (
            run_with(reader, page, "Bravo line").top
            - run_with(reader, page, "Alpha line").top
        )

    assert gap("many", "\n\n\n") == pytest.approx(gap("one", "\n"), abs=0.1)


def test_blank_lines_just_inside_the_braces_leave_no_gap(tmp_path: Path) -> None:
    def top_gap(name: str, body: str) -> float:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "s.cho").write_text(f"{{title:{name}}}\n{body}", encoding="utf-8")
        reader = build(folder, tmp_path / f"{name}.pdf")
        (page,) = song_pages(reader, name)
        return (
            run_with(reader, page, "Alpha line").top
            - run_with(reader, page, "Chorus", whole=True).top
        )

    tight = top_gap("tight", chorus_text("Alpha line", "Bravo line"))
    loose = top_gap(
        "loose", "{start_of_chorus}\n\n\nAlpha line\nBravo line\n\n{end_of_chorus}\n"
    )
    assert loose == pytest.approx(tight, abs=0.1)


def test_blank_lines_between_verses_still_print_each_verse_separately(
    tmp_path: Path,
) -> None:
    folder = one_song_folder(
        tmp_path, "Plain", "Alpha line\nBravo line\n\nCharlie line\n"
    )
    reader = build(folder, tmp_path / "b.pdf")
    (page,) = song_pages(reader, "Plain")
    alpha, bravo, charlie = (
        run_with(reader, page, f"{w} line").top for w in ("Alpha", "Bravo", "Charlie")
    )
    assert charlie - bravo >= (bravo - alpha) + 4
    assert "Chorus" not in flat_text(reader, page)


def flat_text(reader: PdfReader, page: int) -> str:
    return re.sub(r"\s+", " ", reader.pages[page].extract_text())


# A chorus's blank lines don't count towards "16 lines or fewer never splits"


def chorus_page_counts(tmp_path: Path, name: str, gaps: list[int]) -> list[int]:
    """How many of a 15-lyric-line chorus's lines are on each page of the song, when
    four 8-line verses leave too little room for it on their page. Twenty-four more
    lines follow it, so that the song fits on one page at no step of the fit (#48)
    and stays at step 0."""

    def verses(letters: str) -> str:
        return "\n\n".join(
            "\n".join(f"Filler {v}{i} words" for i in range(8)) for v in letters
        )

    lines = [f"Chorus line {i:02d}" for i in range(15)]
    for at in gaps:
        lines.insert(at, "")
    folder = one_song_folder(
        tmp_path / name,
        name,
        f"{verses('abcd')}\n\n" + chorus_text(*lines) + f"\n{verses('efg')}\n",
    )
    reader = build(folder, tmp_path / f"{name}.pdf")
    return [
        sum(r.text.startswith("Chorus line") for r in runs_on(reader, n))
        for n in song_pages(reader, name)
    ]


def test_a_short_chorus_that_does_not_fit_moves_whole_to_the_next_page(
    tmp_path: Path,
) -> None:
    (tmp_path / "plain").mkdir()
    assert chorus_page_counts(tmp_path, "plain", []) == [0, 15]


def test_blank_lines_in_a_chorus_do_not_count_towards_the_unbroken_limit(
    tmp_path: Path,
) -> None:
    (tmp_path / "gapped").mkdir()
    # 15 lyric lines and two gaps: still 16 or fewer lines, so it moves whole.
    assert chorus_page_counts(tmp_path, "gapped", [5, 10]) == [0, 15]
