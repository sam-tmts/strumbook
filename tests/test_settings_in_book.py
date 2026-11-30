"""Bug #74: a StrumBook file's settings live in [book]; the [build] table is gone.

Settings are the keys named after the command-line options (`reference-charts`,
`credits`, `tuning`, ...). Synthetic songs and the public-domain fixture carols only.
"""

import re
import tomllib
from pathlib import Path

import pytest
from book_helpers import (
    assert_clean_error,
    built,
    error_lines,
    run,
    warning_lines,
    write_book,
)
from pdf_helpers import book_map, text_of
from pypdf import PdfReader

from strumbook.bookfile import CHOICES, TYPES
from strumbook.cli import main

ROOT = Path(__file__).resolve().parents[1]
STANDARD = "Standard (GCEA)"
BARITONE = "Baritone (DGBE)"
NAME = "carols.strumbook.toml"
SETTINGS = list(TYPES["song-library"])
BOOLEANS = [k for k, v in TYPES["song-library"].items() if isinstance(v, bool)]
CHOSEN = list(CHOICES)  # tuning, mid-word-chords, slash-chords

# A valid value for each setting, written as TOML, that is not the song library's own.
VALID = {
    **{key: f"{not TYPES['song-library'][key]}".lower() for key in BOOLEANS},
    "mid-word-chords": '"above"',
    "slash-chords": '"as-written"',
    "tuning": '"DGBE"',
    "reference-charts": '["GCEA", "DGBE"]',
}
# Something wrong for each setting, and what the error says about it.
INVALID = {
    **{key: ('"maybe"', f"[book] {key} must be true or false") for key in BOOLEANS},
    "mid-word-chords": ('"sideways"', "[book] mid-word-chords must be"),
    "slash-chords": ('"sideways"', "[book] slash-chords must be"),
    "tuning": ('"EADG"', "[book] tuning must be"),
    "reference-charts": ('"GCEA"', "[book] reference-charts needs a list of tunings"),
}


def _flat(reader: PdfReader, page: int) -> str:
    return re.sub(r"\s+", " ", reader.pages[page].extract_text())


def _charts(reader: PdfReader) -> list[str]:
    """Which chord shapes pages the Reference has, by tuning."""
    pages = book_map(reader).pages_of("Reference")
    text = " ".join(_flat(reader, p) for p in pages)
    return [name for name in (STANDARD, BARITONE) if name in text]


def _named(tmp_path: Path, text: str, name: str = NAME) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# --- The bug as reported ----------------------------------------------------------

REPORTED = """\
[book]
title = "Test"
reference-charts = ["GCEA", "DGBE"]

[sources.mine]
path = "."
folder = "songs"

[songs]
include = "all"
"""


def test_reference_charts_under_book_builds_both_charts_without_a_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = tmp_path / "songs"
    songs.mkdir()
    (songs / "test.cho").write_text("{title: Test}\n[C]Hello\n", encoding="utf-8")
    book = _named(tmp_path, REPORTED, "strumbook.toml")
    out = tmp_path / "out.pdf"
    code, err = run(book, out, capsys=capsys)
    assert code == 0, err
    assert _charts(PdfReader(out)) == [STANDARD, BARITONE]
    assert not warning_lines(err), err
    assert "isn't a setting" not in err


# --- Every setting works under [book] ---------------------------------------------


@pytest.mark.parametrize("key", SETTINGS)
def test_every_setting_is_accepted_under_book_without_a_warning(
    key: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, build=f"{key} = {VALID[key]}")
    code, err = run(book, tmp_path / "book.pdf", capsys=capsys)
    assert code == 0, err
    assert not warning_lines(err), err


def test_the_test_covers_every_setting_the_code_knows() -> None:
    assert set(VALID) == set(SETTINGS) == set(INVALID)


@pytest.mark.parametrize("key", SETTINGS)
def test_a_bad_value_under_book_is_one_error_naming_book_and_the_key(
    key: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    value, message = INVALID[key]
    out = tmp_path / "book.pdf"
    book = write_book(tmp_path, build=f"{key} = {value}", name=NAME)
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, f"{NAME}: {message}")
    assert "[build]" not in err


def test_settings_under_book_change_the_book(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, build="credits = false\nreference = false")
    reader = built(book, tmp_path / "book.pdf", capsys=capsys)
    titles = book_map(reader).titles
    assert "Credits" not in titles
    assert "Reference" not in titles
    assert "Index" in titles


def test_a_setting_beside_the_books_own_keys_works(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(
        tmp_path,
        book='subtitle = "Winter"',
        build='index = false\nreference-charts = ["GCEA", "DGBE"]',
    )
    reader = built(book, tmp_path / "book.pdf", capsys=capsys)
    assert "Index" not in book_map(reader).titles
    assert _charts(reader) == [STANDARD, BARITONE]
    assert "Winter" in text_of(reader)


def test_a_type_chosen_in_book_still_sets_the_defaults_under_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(
        tmp_path,
        songs='pick = ["carols:Away In A Manger", "carols:O Little Town Of Bethlehem"]',
        book='type = "set-list"',
        build="index = true",
    )
    reader = built(book, tmp_path / "book.pdf", capsys=capsys)
    titles = book_map(reader).titles
    assert "Index" in titles  # on, from the file
    assert "Reference" not in titles  # off, from the type


# --- The command line still wins --------------------------------------------------


def test_the_command_line_overrides_reference_charts_in_book(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, build='reference-charts = ["GCEA", "DGBE"]')
    reader = built(
        book, tmp_path / "b.pdf", "--reference-charts", "DGBE", capsys=capsys
    )
    assert _charts(reader) == [BARITONE]


@pytest.mark.parametrize(
    ("setting", "option", "titles_missing"),
    [("credits = true", "off", "Credits"), ("index = false", "on", None)],
)
def test_the_command_line_overrides_an_on_off_setting_in_book(
    setting: str,
    option: str,
    titles_missing: str | None,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    key = setting.split(" ")[0]
    book = write_book(tmp_path, build=setting)
    reader = built(book, tmp_path / "b.pdf", f"--{key}", option, capsys=capsys)
    titles = book_map(reader).titles
    if titles_missing:
        assert titles_missing not in titles
    else:
        assert "Index" in titles


def test_the_command_line_overrides_a_choice_in_book(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, build='tuning = "DGBE"')
    reader = built(book, tmp_path / "b.pdf", "--tuning", "GCEA", capsys=capsys)
    assert _charts(reader) == [STANDARD]


# --- A [build] table stops the build ----------------------------------------------


@pytest.mark.parametrize(
    "table",
    [
        "[build]\ncredits = false\n",
        '[build]\nreference-charts = ["GCEA", "DGBE"]\n',
        "[build]\n",  # even an empty one
        "[build]\nglitter = true\n",  # even with a key that wouldn't be known
        '[build]\ncredits = "maybe"\n',  # even with a bad value
    ],
    ids=["a setting", "reference-charts", "empty", "unknown key", "bad value"],
)
def test_a_build_table_is_an_error_saying_where_its_settings_go(
    table: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    book = write_book(tmp_path, name=NAME)
    book.write_text(book.read_text(encoding="utf-8") + f"\n{table}", encoding="utf-8")
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(
        code,
        err,
        out,
        "[build] is now part of [book]",
        "move its settings under [book]",
    )
    assert error_lines(err)[0].startswith(f"error: {NAME}: [build] is now part of")
    assert error_lines(err)[0].endswith(", above the next table"), err
    assert not warning_lines(err), err
    assert "Traceback" not in err


def test_a_build_table_stops_the_build_even_with_options_on_the_command_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path)
    book.write_text(
        book.read_text(encoding="utf-8") + "\n[build]\ncredits = false\n",
        encoding="utf-8",
    )
    out = tmp_path / "book.pdf"
    code, err = run(book, out, "--credits", "on", capsys=capsys)
    assert_clean_error(code, err, out, "[build] is now part of [book]")


def test_the_build_error_comes_before_the_missing_title_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = '[sources.s]\npath = "."\n\n[songs]\ninclude = "all"\n\n[build]\ncredits = false\n'
    out = tmp_path / "book.pdf"
    code, err = run(_named(tmp_path, text), out, capsys=capsys)
    assert_clean_error(
        code,
        err,
        out,
        f"{NAME}: [build] is now part of [book]",
        "move its settings under [book]",
        ", above the next table",
    )
    assert "title" not in err


# --- Unknown keys under [book] still warn -----------------------------------------


def test_an_unknown_key_under_book_warns_with_the_usual_wording_and_builds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, build="glitter = true\ncredits = false")
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert code == 0, err
    warnings = warning_lines(err)
    assert len(warnings) == 1, err
    assert "[book] glitter" in warnings[0]
    assert "check the spelling" in warnings[0]
    assert "Credits" not in book_map(PdfReader(out)).titles  # the known key applied


def test_a_misspelt_setting_under_book_is_not_applied(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, build='reference-chart = ["GCEA", "DGBE"]')
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert code == 0, err
    assert any("reference-chart " in w for w in warning_lines(err)), err
    assert _charts(PdfReader(out)) == [STANDARD]


# --- No [build] is left in what people read ---------------------------------------

# The one place the words are right: the error that says where settings went.
GONE = "[build] is now part of [book]"


def _readable_files() -> list[Path]:
    files = [ROOT / "README.md"]
    files += sorted((ROOT / "docs").glob("*.md"))
    files += sorted((ROOT / "docs" / "user").rglob("*"))
    files += sorted((ROOT / "src").rglob("*"))
    return [
        p
        for p in files
        if p.is_file()
        and p.suffix in {".md", ".toml", ".py", ".typ", ".txt"}
        and "__pycache__" not in p.parts
    ]


def test_the_search_covers_the_files_it_means_to() -> None:
    names = {p.relative_to(ROOT).as_posix() for p in _readable_files()}
    assert {
        "README.md",
        "docs/architecture.md",
        "docs/user/reference.md",
        "docs/user/examples/christmas-baritone.strumbook.toml",
        "src/strumbook/bookfile.py",
        "src/strumbook/cli.py",
    } <= names
    assert not any(n.startswith("docs/adr/") for n in names)


def test_no_build_table_is_left_in_the_docs_examples_or_code() -> None:
    found = []
    for path in _readable_files():
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            if "[build]" in line.replace(GONE, ""):
                found.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert found == []


def test_help_does_not_mention_a_build_table(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    assert "[build]" not in out
    assert "[book]" in out  # it says where the settings are


def test_the_examples_have_no_build_table() -> None:
    for path in sorted((ROOT / "docs" / "user" / "examples").glob("*.toml")):
        with path.open("rb") as stream:
            assert "build" not in tomllib.load(stream), path.name


# --- ADR-0003 records the change --------------------------------------------------

ADR = ROOT / "docs" / "adr" / "0003-strumbook-files.md"


def test_adr_0003_records_the_change_and_its_folder_shortcut_drops_build() -> None:
    text = ADR.read_text(encoding="utf-8")
    shortcut = next(line for line in text.splitlines() if "The folder shortcut" in line)
    assert "strumbook build" not in shortcut
    assert "strumbook SONGS_DIR" in shortcut
    assert "2026-11-30" in text
    assert "[book]" in text
