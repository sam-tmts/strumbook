"""Issue #30: `--chords on|off` and `chords = true|false`, a book without chord
diagrams. Synthetic songs and the fixture carols only."""

import re
from pathlib import Path

import pytest
from book_helpers import (
    AWAY,
    BETHLEHEM,
    assert_clean_error,
    built,
    page_text,
    run,
    warning_lines,
    write_book,
    write_songs,
)
from pdf_helpers import book_map, text_of
from pypdf import PdfReader

from strumbook.cli import main

# A fretted dot is a circle path at its own offset (as in test_reference.py).
_DOT = re.compile(r"q ([\d.]+) 0 0 -\1 (\S+) (\S+) cm/c0 cs [\d. ]+ scn 0 3\.6850393 m")

SONGS = {
    "apple": "{title:Apple}\n[G]Fa la [C]la la\n[Am]Tra la [D7]la la\n",
    "mango": "{title:Mango}\n[F]Sing a [Zq9]song\n",  # Zq9 has no diagram
}
SETLIST_BODY = f'[[songs.set]]\nname = "Set 1"\nsongs = ["{AWAY}", "{BETHLEHEM}"]\n'


def _dots(reader: PdfReader, pages: range) -> int:
    found = 0
    for n in pages:
        stream = reader.pages[n].get_contents().get_data().decode("latin-1")
        found += len(_DOT.findall(stream.replace("\n", " ")))
    return found


def _song_pages(reader: PdfReader, titles: list[str]) -> list[int]:
    pages = book_map(reader)
    return [n for t in titles for n in pages.pages_of(t)]


def _has_column(reader: PdfReader, titles: list[str]) -> bool:
    return any(
        "GCEA" in reader.pages[n].extract_text() for n in _song_pages(reader, titles)
    )


def _library(tmp_path: Path, build: str = "") -> Path:
    return write_book(
        tmp_path,
        sources=f"[sources.s]\npath = '{write_songs(tmp_path / 'songs', SONGS)}'\n",
        build=build,
    )


def _setlist(tmp_path: Path, build: str = "") -> Path:
    return write_book(
        tmp_path, songs=SETLIST_BODY, book='type = "set-list"', build=build
    )


def _words(reader: PdfReader, pages: range) -> str:
    """Page text without digits and the tuning heading, to compare across layouts."""
    return " ".join(re.sub(r"\d+|GCEA", "", page_text(reader, pages)).split())


# The command line.


def test_a_song_library_has_diagrams_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(_library(tmp_path), tmp_path / "b.pdf", capsys=capsys)
    assert _has_column(reader, ["Apple", "Mango"])
    assert _dots(reader, range(len(reader.pages)))


def test_chords_off_leaves_no_diagrams_on_any_song_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(
        _library(tmp_path), tmp_path / "b.pdf", "--chords", "off", capsys=capsys
    )
    pages = _song_pages(reader, ["Apple", "Mango"])
    assert pages
    assert not _has_column(reader, ["Apple", "Mango"])
    assert not _dots(reader, _pages_range(pages))
    assert len(book_map(reader).pages_of("Apple")) == 1


def _pages_range(pages: list[int]) -> range:
    assert pages == list(range(pages[0], pages[-1] + 1))
    return range(pages[0], pages[-1] + 1)


def test_chords_off_keeps_the_songs_words_and_changes_nothing_else(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    on = built(_library(tmp_path), tmp_path / "on.pdf", capsys=capsys)
    off = built(
        _library(tmp_path), tmp_path / "off.pdf", "--chords", "off", capsys=capsys
    )
    on_map, off_map = book_map(on), book_map(off)
    assert off_map.titles == on_map.titles
    assert off_map.page_count == on_map.page_count
    for title in ["Apple", "Mango"]:
        words = _words(off, off_map.pages_of(title))
        assert words == _words(on, on_map.pages_of(title))
        assert "Fa la" in words or "Sing a" in words


def test_chords_on_on_the_command_line_is_the_same_as_the_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    default = built(_library(tmp_path), tmp_path / "d.pdf", capsys=capsys)
    chosen = built(
        _library(tmp_path), tmp_path / "o.pdf", "--chords", "on", capsys=capsys
    )
    assert text_of(chosen) == text_of(default)
    assert _dots(chosen, range(len(chosen.pages))) == _dots(
        default, range(len(default.pages))
    )


def test_a_bad_value_on_the_command_line_is_a_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "b.pdf"
    with pytest.raises(SystemExit) as exc:
        main([str(_library(tmp_path)), str(out), "--chords", "maybe"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "invalid choice" in err
    assert "--chords" in err
    assert not out.exists()


# Warnings.


def test_a_missing_diagram_warns_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, err = run(_library(tmp_path), tmp_path / "b.pdf", capsys=capsys)
    assert code == 0, err
    assert [w for w in warning_lines(err) if "Mango: no chord shape for Zq9" in w]


def test_chords_off_prints_no_diagram_warnings_and_does_not_count_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([str(_library(tmp_path)), str(tmp_path / "b.pdf")])
    assert code == 0
    assert "1 warning\n" in capsys.readouterr().out
    code = main(
        [
            str(_library(tmp_path)),
            str(tmp_path / "c.pdf"),
            "--chords",
            "off",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert "no chord shape for" not in captured.err
    assert "0 warnings" in captured.out


def test_other_warnings_are_still_printed_with_chords_off(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = write_songs(
        tmp_path / "songs", {"a": "{title:Tune}\n{frobnicate: x}\n[Zq9]la\n"}
    )
    code = main([str(songs), str(tmp_path / "b.pdf"), "--chords", "off"])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    warnings = warning_lines(captured.err)
    assert len(warnings) == 1
    assert "frobnicate" in warnings[0]
    assert "1 warning\n" in captured.out


# The StrumBook file.


def test_chords_false_in_build_turns_diagrams_off(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "b.pdf"
    code, err = run(_library(tmp_path, "chords = false"), out, capsys=capsys)
    assert code == 0, err
    reader = PdfReader(out)
    assert not _has_column(reader, ["Apple", "Mango"])
    assert not _dots(reader, _pages_range(_song_pages(reader, ["Apple", "Mango"])))
    assert "no chord shape for" not in err


def test_chords_true_in_build_keeps_diagrams(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(
        _library(tmp_path, "chords = true"), tmp_path / "b.pdf", capsys=capsys
    )
    assert _has_column(reader, ["Apple", "Mango"])


def test_chords_on_on_the_command_line_overrides_false_in_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = _library(tmp_path, "chords = false")
    reader = built(book, tmp_path / "b.pdf", "--chords", "on", capsys=capsys)
    assert _has_column(reader, ["Apple", "Mango"])


def test_chords_off_on_the_command_line_overrides_true_in_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = _library(tmp_path, "chords = true")
    reader = built(book, tmp_path / "b.pdf", "--chords", "off", capsys=capsys)
    assert not _has_column(reader, ["Apple", "Mango"])


@pytest.mark.parametrize(
    "line", ['chords = "off"', 'chords = "on"', "chords = 1", 'chords = "false"']
)
def test_a_bad_value_in_build_is_a_one_line_error(
    line: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "b.pdf"
    code, err = run(_library(tmp_path, line), out, capsys=capsys)
    assert_clean_error(code, err, out, "[build] chords must be true or false")


# Set lists.


def test_a_set_list_has_no_diagrams_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(_setlist(tmp_path), tmp_path / "g.pdf", capsys=capsys)
    pages = _song_pages(reader, ["Away In A Manger", "O Little Town Of Bethlehem"])
    assert pages
    assert not _has_column(reader, ["Away In A Manger", "O Little Town Of Bethlehem"])
    assert not _dots(reader, _pages_range(pages))


@pytest.mark.parametrize("where", ["build", "command line"])
def test_a_set_list_can_bring_diagrams_back(
    where: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    if where == "build":
        book, flags = _setlist(tmp_path, "chords = true"), []
    else:
        book, flags = _setlist(tmp_path), ["--chords", "on"]
    reader = built(book, tmp_path / "g.pdf", *flags, capsys=capsys)
    assert _has_column(reader, ["Away In A Manger", "O Little Town Of Bethlehem"])


def test_a_set_list_with_diagrams_on_can_be_turned_off_again_on_the_command_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = _setlist(tmp_path, "chords = true")
    reader = built(book, tmp_path / "g.pdf", "--chords", "off", capsys=capsys)
    assert not _has_column(reader, ["Away In A Manger", "O Little Town Of Bethlehem"])


def test_the_picked_list_type_given_on_the_command_line_has_no_diagrams(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, songs=f'pick = ["{AWAY}"]')
    reader = built(book, tmp_path / "g.pdf", "--type", "set-list", capsys=capsys)
    assert not _has_column(reader, ["Away In A Manger"])


# The Reference pages are separate.


@pytest.mark.parametrize("tuning", ["GCEA", "DGBE"])
def test_the_reference_chart_keeps_its_diagrams_with_chords_off(
    tuning: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    flags = ["--tuning", tuning]
    on = built(_library(tmp_path), tmp_path / "on.pdf", *flags, capsys=capsys)
    off = built(
        _library(tmp_path),
        tmp_path / "off.pdf",
        *flags,
        "--chords",
        "off",
        capsys=capsys,
    )
    on_ref, off_ref = (
        book_map(on).pages_of("Reference"),
        book_map(off).pages_of("Reference"),
    )
    assert len(off_ref) == len(on_ref) == 2
    assert _dots(off, off_ref) == _dots(on, on_ref) > 0
    assert page_text(off, off_ref) == page_text(on, on_ref)
    assert "Chord shapes" in page_text(off, off_ref)


def test_a_set_list_with_chords_off_and_reference_on_still_has_the_chart(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = _setlist(tmp_path, "reference = true")
    reader = built(book, tmp_path / "g.pdf", capsys=capsys)
    chart = book_map(reader).pages_of("Reference")
    assert len(chart) == 2
    assert _dots(reader, chart) > 0
    assert not _has_column(reader, ["Away In A Manger", "O Little Town Of Bethlehem"])


def test_reference_off_and_chords_on_are_independent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(
        _library(tmp_path), tmp_path / "b.pdf", "--reference", "off", capsys=capsys
    )
    assert "Reference" not in book_map(reader).titles
    assert _has_column(reader, ["Apple", "Mango"])


# The set-list default suppresses warnings too.


def _setlist_with_unknown_chord(tmp_path: Path, build: str = "") -> Path:
    songs = write_songs(tmp_path / "synth", {"odd": "{title:Odd}\n[Zq9]la [G]la\n"})
    return write_book(
        tmp_path,
        sources=f"[sources.s]\npath = '{songs}'\n",
        songs='[[songs.set]]\nname = "Set 1"\nsongs = ["s:odd"]\n',
        book='type = "set-list"',
        build=build,
    )


def test_a_set_list_by_default_prints_no_diagram_warnings_and_counts_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = _setlist_with_unknown_chord(tmp_path)
    code = main([str(book), str(tmp_path / "g.pdf")])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert "no chord shape for" not in captured.err
    assert "0 warnings" in captured.out


@pytest.mark.parametrize("where", ["build", "command line"])
def test_a_set_list_with_diagrams_on_warns_about_a_missing_diagram(
    where: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    if where == "build":
        book, flags = _setlist_with_unknown_chord(tmp_path, "chords = true"), []
    else:
        book, flags = _setlist_with_unknown_chord(tmp_path), ["--chords", "on"]
    code = main([str(book), str(tmp_path / "g.pdf"), *flags])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert "Odd: no chord shape for Zq9" in captured.err
    assert "1 warning\n" in captured.out


# The title page names the song diagrams' tuning, so only when chords are on (#41).

STANDARD_LINE = "Chord shapes: standard ukulele (GCEA)"
BARITONE_LINE = "Chord shapes: baritone ukulele (DGBE)"


def _title_page(reader: PdfReader) -> str:
    return " ".join(reader.pages[0].extract_text().split())


@pytest.mark.parametrize(
    ("kind", "build", "flags", "has_line"),
    [
        ("library", "", [], True),
        ("library", "", ["--chords", "off"], False),  # the Reference alone: no line
        ("library", "", ["--reference", "off"], True),  # the diagrams are still on
        ("library", "", ["--chords", "off", "--reference", "off"], False),
        ("library", "chords = false\nreference = false", [], False),
        ("library", "chords = false\nreference = false", ["--chords", "on"], True),
        ("set-list", "", [], False),
        ("set-list", "chords = true", [], True),
        ("set-list", "reference = true", [], False),  # the Reference alone: no line
        ("set-list", "", ["--chords", "on"], True),
        ("set-list", "", ["--reference", "on"], False),
        ("set-list", "chords = true", ["--chords", "off"], False),
    ],
)
@pytest.mark.parametrize("tuning", ["GCEA", "DGBE"])
def test_the_title_page_names_the_tuning_only_with_chords_on(
    kind: str,
    build: str,
    flags: list[str],
    has_line: bool,
    tuning: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    build = f'{build}\ntuning = "{tuning}"'
    book = _library(tmp_path, build) if kind == "library" else _setlist(tmp_path, build)
    reader = built(book, tmp_path / "b.pdf", *flags, capsys=capsys)
    line, other = (STANDARD_LINE, BARITONE_LINE)
    if tuning == "DGBE":
        line, other = other, line
    title = _title_page(reader)
    assert (line in title) is has_line
    assert other not in title
    assert "Chord shapes" not in title or has_line


def test_nothing_else_on_the_title_page_changes_when_the_tuning_line_goes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    on = built(_library(tmp_path), tmp_path / "on.pdf", capsys=capsys)
    off = built(
        _library(tmp_path),
        tmp_path / "off.pdf",
        "--chords",
        "off",
        "--reference",
        "off",
        capsys=capsys,
    )
    assert _title_page(off) == " ".join(
        _title_page(on).replace(STANDARD_LINE, "").split()
    )


# Issue #41: the line follows the song diagrams, and names each Reference chart in
# another tuning once. (flags, the line, or None for no line)

# The lines are regular expressions; "ukulele" may follow a tuning named in Reference.
STANDARD = r"standard ukulele \(GCEA\)"
BARITONE_IN_REFERENCE = r"baritone \(DGBE\)"
BARITONE = r"baritone ukulele \(DGBE\)"
STANDARD_IN_REFERENCE = r"standard \(GCEA\)"
LINE_TABLE = [
    ([], f"Chord shapes: {STANDARD}"),
    (
        ["--reference-charts", "GCEA,DGBE"],
        f"Chord shapes: {STANDARD}, with {BARITONE_IN_REFERENCE} in Reference",
    ),
    (
        ["--tuning", "DGBE", "--reference-charts", "GCEA"],
        f"Chord shapes: {BARITONE}, with {STANDARD_IN_REFERENCE} in Reference",
    ),
    (
        ["--reference-charts", "DGBE", "--reference", "off"],
        f"Chord shapes: {STANDARD}",
    ),
    (["--chords", "off"], None),
    (["--chords", "off", "--reference-charts", "DGBE"], None),
    (["--chords", "off", "--reference", "off"], None),
]


def test_chords_off_with_only_a_baritone_chart_has_no_tuning_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = built(
        _library(tmp_path),
        tmp_path / "b.pdf",
        "--chords",
        "off",
        "--reference-charts",
        "DGBE",
        capsys=capsys,
    )
    assert "Chord shapes" in page_text(reader, book_map(reader).pages_of("Reference"))
    assert "Chord shapes:" not in _title_page(reader)
    assert STANDARD_LINE not in _title_page(reader)


@pytest.mark.parametrize(("flags", "line"), LINE_TABLE)
@pytest.mark.parametrize("kind", ["library", "set-list"])
def test_the_title_page_line_follows_the_song_diagrams_and_lists_the_reference(
    kind: str,
    flags: list[str],
    line: str | None,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    book = _library(tmp_path) if kind == "library" else _setlist(tmp_path)
    if kind == "set-list":  # a set list defaults to no diagrams and no Reference
        if "--chords" not in flags:
            flags = ["--chords", "on", *flags]
        if "--reference" not in flags:
            flags = ["--reference", "on", *flags]
    reader = built(book, tmp_path / "b.pdf", *flags, capsys=capsys)
    title = _title_page(reader)
    if line is None:
        assert "Chord shapes:" not in title
        assert "ukulele (" not in title
        return
    assert re.search(line, title), title
    assert title.count("Chord shapes:") == 1
    for tuning in ("GCEA", "DGBE"):  # each tuning is named once
        assert title.count(f"({tuning})") == (1 if tuning in line else 0)
    assert title.count("in Reference") == line.count("in Reference")
    assert "in the Reference" not in title


def test_the_tuning_line_follows_the_build_table_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = _library(tmp_path, 'chords = false\nreference-charts = ["DGBE"]')
    reader = built(book, tmp_path / "b.pdf", capsys=capsys)
    assert "Chord shapes:" not in _title_page(reader)
