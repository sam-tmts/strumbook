"""Issue #47: a chorus repeated word for word prints once, then a marker.

Collapse happens only at steps 3 and 4 of the progressive fit (#48), when a song
doesn't fit on one page at step 2. So each collapse test builds a song padded with
filler verses until it needs step 3 or 4, and `collapsed_pdf` checks it got there (its
filler text is 12pt or 11.5pt). The padding is measured: a song lands at step 3 or 4
within a few lines either way. Songs are the public-domain fixture carols or synthetic.
"""

import re
from pathlib import Path

import pytest
from book_helpers import built, write_book
from pdf_helpers import FIXTURES, book_map
from pypdf import PdfReader

from strumbook.chordpro import read_song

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


# The PDF


def filler(lines: int) -> str:
    """Verses of 8 lines (the last may be shorter) that take up room on the page."""
    out = []
    for i in range(lines):
        out.append(f"[G]Filler line {i + 1} of the [D]song")
        if i % 8 == 7:
            out.append("")
    return "\n".join(out) + "\n"


def write_song(folder: Path, title: str, body: str, pad: int = 0) -> None:
    """A song file in `folder`: the body, then `pad` lines of filler."""
    folder.mkdir(parents=True, exist_ok=True)
    text = f"{{title:{title}}}\n{body}\n{filler(pad)}"
    (folder / f"{title}.cho").write_text(text, encoding="utf-8")


def collapsed_pdf(
    folder: Path, out: Path, capsys: pytest.CaptureFixture[str], *titles: str
) -> PdfReader:
    """Build the folder's songs as a book. Each of `titles` was padded to need step 3
    or 4, which the filler's size shows."""
    source = f"[sources.songs]\npath = '{folder}'\n"
    book_file = write_book(out.parent, sources=source)
    reader = built(book_file, out, capsys=capsys)
    for title in titles:
        sizes = {
            round(r[2], 1)
            for r in text_runs(song_pages(reader, title))
            if "Filler" in r[0]
        }
        assert sizes <= {12.0, 11.5} and sizes, (title, sizes)  # it reached step 3 or 4
    return reader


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


# Lines of filler that take each song to step 3 or 4.
DING_PAD = 30
MARKER_PAD = 45
TRIPLE_PAD = 41
PAIR_PAD = 46


def ding_folder(tmp_path: Path) -> Path:
    """Ding Dong, as in the fixtures, with filler after it."""
    text = (FIXTURES / f"{DING_T}.cho").read_text(encoding="utf-8")
    folder = tmp_path / "ding"
    folder.mkdir()
    (folder / "Ding.cho").write_text(text + "\n" + filler(DING_PAD), encoding="utf-8")
    return folder


def test_ding_dongs_repeated_choruses_become_markers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = collapsed_pdf(ding_folder(tmp_path), tmp_path / "b.pdf", capsys, DING_T)
    text = flat(song_pages(reader, DING_T))
    assert text.count(CHORUS_WORDS) == 1
    assert text.count("Chorus") == 3
    first, second, third = (m.start() for m in re.finditer("Chorus", text))
    assert first < text.index(CHORUS_WORDS) < second < third


def test_the_full_chorus_comes_before_the_first_marker_and_verses_stay(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = collapsed_pdf(ding_folder(tmp_path), tmp_path / "b.pdf", capsys, DING_T)
    text = flat(song_pages(reader, DING_T))
    for verse_words in ("Ding dong! merrily", "E'en so here", "Pray you, dutifully"):
        assert verse_words in text
    assert text.index("E'en so") < text.rindex("Chorus")


def test_markers_are_searchable_grey_text_and_never_red(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = collapsed_pdf(ding_folder(tmp_path), tmp_path / "b.pdf", capsys, DING_T)
    labels = [r for r in text_runs(song_pages(reader, DING_T)) if r[0] == "Chorus"]
    assert len(labels) == 3  # the first chorus's label and two markers
    for _, fill, size in labels:
        assert fill == pytest.approx(GREY, abs=0.01)
        assert size == pytest.approx(10, abs=1.5)  # 10pt, scaled with the step


def test_a_marker_prints_none_of_the_choruss_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    same = chorus("[Am]Sing a [F]song")
    write_song(
        tmp_path / "songs",
        "Marker Only",
        f"[G]Verse\n\n{same}\n[G]Verse two\n\n{same}",
        MARKER_PAD,
    )
    reader = collapsed_pdf(
        tmp_path / "songs", tmp_path / "b.pdf", capsys, "Marker Only"
    )
    text = flat(song_pages(reader, "Marker Only"))
    assert text.count("Sing a") == 1
    assert text.count("Chorus") == 2


def synthetic_choruses(tmp_path: Path, third: str) -> Path:
    first = chorus("[G]Sing a [D]song of Zorbo")
    write_song(
        tmp_path / "songs",
        "Triple Refrain",
        f"[G]Verse one\n\n{first}\n[G]Verse two\n\n{first}\n[G]Verse three\n\n{third}",
        TRIPLE_PAD,
    )
    return tmp_path / "songs"


def test_a_chorus_that_differs_by_one_word_stays_in_full(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = synthetic_choruses(tmp_path, chorus("[G]Sing a [D]song of Wombat"))
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", capsys, "Triple Refrain")
    text = flat(song_pages(reader, "Triple Refrain"))
    assert text.count("Zorbo") == 1  # the second chorus collapsed
    assert text.count("Wombat") == 1  # the changed third chorus stays in full
    assert text.count("Chorus") == 3


def test_a_chorus_that_differs_by_one_chord_stays_in_full(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = synthetic_choruses(tmp_path, chorus("[G]Sing a [C]song of Zorbo"))
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", capsys, "Triple Refrain")
    text = flat(song_pages(reader, "Triple Refrain"))
    assert text.count("Zorbo") == 2  # the first and the changed third
    assert text.count("Chorus") == 3


def test_other_songs_in_the_book_keep_every_chorus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "songs"
    same = chorus("[G]Sing a [D]song")
    body = f"{same}\n[G]Verse\n\n{same}"
    write_song(folder, "Alpha", body, PAIR_PAD)  # needs step 3 or 4
    write_song(folder, "Beta", body)  # fits at step 0
    reader = collapsed_pdf(folder, tmp_path / "b.pdf", capsys, "Alpha")
    assert flat(song_pages(reader, "Alpha")).count("Sing a") == 1
    assert flat(song_pages(reader, "Beta")).count("Sing a") == 2


# A song that fits before step 3 prints every chorus


def test_a_normal_build_prints_every_ding_dong_chorus_in_full(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    reader = built(write_book(tmp_path), out, capsys=capsys)
    text = flat(song_pages(reader, DING_T))
    assert text.count(CHORUS_WORDS) == 3
    assert text.count("Chorus") == 3
