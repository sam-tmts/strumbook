"""Issue #47: a chorus repeated word for word prints once, then a marker.

The switch is `BookSong.collapse_choruses`. It is off by default and forces collapse
at every step of the progressive fit (#48), which also collapses repeated choruses by
itself at its steps 3 and 4 (see test_progressive_fit.py). These tests turn the switch
on with `dataclasses.replace` and call the renderer directly. Songs are the
public-domain fixture carols or synthetic.
"""

import re
from dataclasses import fields, replace
from pathlib import Path

import pytest
from pdf_helpers import FIXTURES, book_map
from pypdf import PdfReader

from strumbook.bookfile import TYPES
from strumbook.chordpro import read_song
from strumbook.cli import main
from strumbook.render import render

GREY = (0.42, 0.447, 0.502)  # #6b7280
DING_T = "Ding Dong Merrily On High"
CHORUS_WORDS = "Hosanna in"


def chorus(*lines: str) -> str:
    return "{start_of_chorus}\n" + "\n".join(lines) + "\n{end_of_chorus}\n"


def song_blocks(tmp_path: Path, body: str) -> tuple:
    path = tmp_path / "s.cho"
    path.write_text("{title:Synthetic}\n" + body, encoding="utf-8")
    return read_song(path).blocks


def repeats(tmp_path: Path, body: str) -> list[bool]:
    from strumbook.book import chorus_repeats

    return chorus_repeats(song_blocks(tmp_path, body))


# chorus_repeats


def test_the_first_chorus_is_never_a_repeat_and_an_identical_second_is(
    tmp_path: Path,
) -> None:
    body = (
        chorus("[G]Sing a [D]song") + "\n[C]A verse\n\n" + chorus("[G]Sing a [D]song")
    )
    assert repeats(tmp_path, body) == [False, False, True]


def test_two_identical_repeats_in_a_row_are_both_repeats(tmp_path: Path) -> None:
    same = chorus("[G]Sing a [D]song")
    assert repeats(tmp_path, f"{same}\n{same}\n{same}") == [False, True, True]


def test_a_chorus_that_differs_by_one_word_is_not_a_repeat(tmp_path: Path) -> None:
    body = chorus("[G]Sing a [D]song") + "\n" + chorus("[G]Sing a [D]tune")
    assert repeats(tmp_path, body) == [False, False]


def test_a_chorus_that_differs_by_one_chord_is_not_a_repeat(tmp_path: Path) -> None:
    body = chorus("[G]Sing a [D]song") + "\n" + chorus("[G]Sing a [C]song")
    assert repeats(tmp_path, body) == [False, False]


def test_a_chorus_with_an_extra_line_is_not_a_repeat(tmp_path: Path) -> None:
    body = chorus("[G]Sing") + "\n" + chorus("[G]Sing", "[G]Again")
    assert repeats(tmp_path, body) == [False, False]


def test_a_repeat_may_match_any_earlier_chorus_not_just_the_last(
    tmp_path: Path,
) -> None:
    a, b = chorus("[G]First tune"), chorus("[C]Second tune")
    assert repeats(tmp_path, f"{a}\n{b}\n{a}") == [False, False, True]


def test_repeated_verses_are_never_repeats(tmp_path: Path) -> None:
    assert repeats(tmp_path, "[G]La la\n\n[G]La la\n\n[G]La la\n") == [
        False,
        False,
        False,
    ]


def test_a_chorus_that_matches_an_earlier_verse_is_not_a_repeat(
    tmp_path: Path,
) -> None:
    body = "[G]La la\n\n" + chorus("[G]La la")
    assert repeats(tmp_path, body) == [False, False]


def test_a_song_with_no_choruses_gives_all_false(tmp_path: Path) -> None:
    assert repeats(tmp_path, "[G]One\n\n[C]Two\n") == [False, False]


def test_an_empty_song_gives_an_empty_list(tmp_path: Path) -> None:
    from strumbook.book import chorus_repeats

    assert chorus_repeats(()) == []
    assert repeats(tmp_path, "") == []


def test_ding_dong_repeats_its_second_and_third_chorus() -> None:
    from strumbook.book import chorus_repeats

    song = read_song(FIXTURES / f"{DING_T}.cho")
    flags = chorus_repeats(song.blocks)
    assert len(flags) == len(song.blocks)
    choruses = [f for f, b in zip(flags, song.blocks, strict=True) if b.chorus]
    assert choruses == [False, True, True]
    assert not any(f for f, b in zip(flags, song.blocks, strict=True) if not b.chorus)


# The switch on BookSong


def test_the_switch_is_off_by_default() -> None:
    from strumbook.book import BookSong

    default = {f.name: f.default for f in fields(BookSong)}["collapse_choruses"]
    assert default is False


# The PDF


def collapsed_pdf(folder: Path, out: Path, title: str) -> PdfReader:
    """Render the folder's book with the switch on for the song called `title`."""
    from strumbook.book import read_book

    book = read_book(folder)
    songs = tuple(
        replace(s, collapse_choruses=True) if s.song.title == title else s
        for s in book.songs
    )
    settings = {**TYPES["song-library"], "reference-charts": ["GCEA"]}
    render(
        replace(book, songs=songs),
        out,
        settings,
        kind="song-library",
        edition="Test",
        built="1 January 2026",
    )
    return PdfReader(out)


def song_pages(reader: PdfReader, title: str) -> list:
    return [reader.pages[n] for n in book_map(reader).pages_of(title)]


def text_runs(pages: list) -> list[tuple[str, tuple[float, ...], float]]:
    """(text, fill colour, font size) for each run of text, in drawing order."""
    runs: list[tuple[str, tuple[float, ...], float]] = []
    fill: list[tuple[float, ...]] = [()]

    def before(op: bytes, args: list, cm: list, tm: list) -> None:
        if op == b"scn":
            fill[0] = tuple(round(float(a), 3) for a in args)

    def visit(text: str, cm: list, tm: list, font: object, size: float) -> None:
        if text.strip():
            runs.append((text.strip(), fill[0], size))

    for page in pages:
        page.extract_text(visitor_operand_before=before, visitor_text=visit)
    return runs


def flat(pages: list) -> str:
    return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in pages))


def test_ding_dongs_repeated_choruses_become_markers(tmp_path: Path) -> None:
    reader = collapsed_pdf(FIXTURES, tmp_path / "b.pdf", DING_T)
    text = flat(song_pages(reader, DING_T))
    assert text.count(CHORUS_WORDS) == 1
    assert text.count("Chorus") == 3
    first, second, third = (m.start() for m in re.finditer("Chorus", text))
    assert first < text.index(CHORUS_WORDS) < second < third


def test_the_full_chorus_comes_before_the_first_marker_and_verses_stay(
    tmp_path: Path,
) -> None:
    reader = collapsed_pdf(FIXTURES, tmp_path / "b.pdf", DING_T)
    text = flat(song_pages(reader, DING_T))
    for verse_words in ("Ding dong! merrily", "E'en so here", "Pray you, dutifully"):
        assert verse_words in text
    assert text.index("E'en so") < text.rindex("Chorus")


def test_markers_are_searchable_grey_ten_point_text_and_never_red(
    tmp_path: Path,
) -> None:
    reader = collapsed_pdf(FIXTURES, tmp_path / "b.pdf", DING_T)
    labels = [r for r in text_runs(song_pages(reader, DING_T)) if r[0] == "Chorus"]
    assert len(labels) == 3  # the first chorus's label and two markers
    for _, fill, size in labels:
        assert fill == pytest.approx(GREY, abs=0.01)
        assert size == pytest.approx(10, abs=0.1)


def test_a_marker_prints_none_of_the_choruss_lines(tmp_path: Path) -> None:
    folder = tmp_path / "songs"
    folder.mkdir()
    same = chorus("[Am]Sing a [F]song")
    (folder / "s.cho").write_text(
        f"{{title:Marker Only}}\n[G]Verse\n\n{same}\n[G]Verse two\n\n{same}",
        encoding="utf-8",
    )
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", "Marker Only")
    text = flat(song_pages(reader, "Marker Only"))
    assert text.count("Sing a") == 1
    assert text.count("Chorus") == 2


def synthetic_choruses(tmp_path: Path, third: str) -> Path:
    folder = tmp_path / "songs"
    folder.mkdir()
    first = chorus("[G]Sing a [D]song of Zorbo")
    (folder / "s.cho").write_text(
        f"{{title:Triple Refrain}}\n[G]Verse one\n\n{first}\n[G]Verse two\n\n{first}\n"
        f"[G]Verse three\n\n{third}",
        encoding="utf-8",
    )
    return folder


def test_a_chorus_that_differs_by_one_word_stays_in_full(tmp_path: Path) -> None:
    folder = synthetic_choruses(tmp_path, chorus("[G]Sing a [D]song of Wombat"))
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", "Triple Refrain")
    text = flat(song_pages(reader, "Triple Refrain"))
    assert text.count("Zorbo") == 1  # the second chorus collapsed
    assert text.count("Wombat") == 1  # the changed third chorus stays in full
    assert text.count("Chorus") == 3


def test_a_chorus_that_differs_by_one_chord_stays_in_full(tmp_path: Path) -> None:
    folder = synthetic_choruses(tmp_path, chorus("[G]Sing a [C]song of Zorbo"))
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", "Triple Refrain")
    text = flat(song_pages(reader, "Triple Refrain"))
    assert text.count("Zorbo") == 2  # the first and the changed third
    assert text.count("Chorus") == 3


def test_other_songs_in_the_book_keep_every_chorus(tmp_path: Path) -> None:
    folder = tmp_path / "songs"
    folder.mkdir()
    same = chorus("[G]Sing a [D]song")
    for name in ("Alpha", "Beta"):
        (folder / f"{name}.cho").write_text(
            f"{{title:{name}}}\n{same}\n[G]Verse\n\n{same}", encoding="utf-8"
        )
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", "Alpha")
    assert flat(song_pages(reader, "Alpha")).count("Sing a") == 1
    assert flat(song_pages(reader, "Beta")).count("Sing a") == 2


# With the switch off, a song that fits at step 0 prints every chorus


def test_a_normal_build_prints_every_ding_dong_chorus_in_full(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    assert main(["build", str(FIXTURES), "-o", str(out)]) == 0
    capsys.readouterr()
    reader = PdfReader(out)
    text = flat(song_pages(reader, DING_T))
    assert text.count(CHORUS_WORDS) == 3
    assert text.count("Chorus") == 3
