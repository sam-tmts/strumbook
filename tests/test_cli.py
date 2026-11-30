"""Observable CLI behaviour, not implementation details."""

import re
import shutil
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest
from book_helpers import write_book
from pdf_helpers import FIXTURES
from pypdf import PdfReader

from strumbook.cli import main


def test_help_describes_current_capability(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    output = capsys.readouterr()
    assert "usage: strumbook" in output.out
    assert "--version" in output.out
    assert "BOOK [OUTPUT.pdf]" in output.out
    assert "not implemented yet" not in output.out
    assert output.err == ""


def test_version_comes_from_package_metadata(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"strumbook {version('strumbook')}"


def test_installed_metadata_matches_project_version() -> None:
    project = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with project.open("rb") as stream:
        expected = tomllib.load(stream)["project"]["version"]
    assert version("strumbook") == expected


def test_unknown_arguments_fail(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--not-a-real-option"])
    assert exc.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("argv", "option"),
    [
        (["songs", "book.pdf", "--mid-word-chords", "sideways"], "--mid-word-chords"),
        (["songs", "book.pdf", "--pdf-tags", "maybe"], "--pdf-tags"),
    ],
)
def test_bad_option_values_are_usage_errors(
    argv: list[str], option: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "usage:" in err
    assert option in err


@pytest.mark.parametrize("argument", ["--help", "--version"])
def test_module_entry_point_runs_from_another_directory(
    argument: str, tmp_path: Path
) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "strumbook", argument],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "strumbook" in result.stdout
    assert result.stderr == ""


REFERENCE_OPTIONS = ["--reference", "--reference-notes", "--reference-charts"]

# Every option of `strumbook`, in the order --help lists them.
BUILD_OPTIONS_IN_ORDER = [
    "--help",
    "--version",
    "--title",
    "--edition",
    "--type",
    "--title-page",
    "--chords",
    "--index",
    "--navigation",
    *REFERENCE_OPTIONS,
    "--credits",
    "--set-breaks",
    "--mid-word-chords",
    "--tuning",
    "--slash-chords",
    "--pdf-tags",
]


def build_help(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> tuple[list[str], list[str]]:
    """The long options in `--help`: (usage line, options list), in order.

    Options are whole tokens: argparse wraps the usage line, and `--reference`
    is a prefix of the other two.
    """
    monkeypatch.setenv("COLUMNS", "80")
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    text = capsys.readouterr().out
    usage, _, rest = text.partition("\n\n")
    assert usage.startswith("usage: strumbook")
    options_section = rest.split("\noptions:\n", 1)[1]
    in_usage = re.findall(r"(?<![\w-])--[a-z][a-z-]*", usage)
    in_list = [
        match
        for line in options_section.splitlines()
        if re.match(r"  -", line)
        for match in re.findall(r"(?<![\w-])--[a-z][a-z-]*", line.split("  ")[1])
    ]
    return in_usage, in_list


def test_help_lists_the_reference_options_together(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    in_usage, in_list = build_help(capsys, monkeypatch)
    for where, options in (("usage line", in_usage), ("options list", in_list)):
        positions = [options.index(name) for name in REFERENCE_OPTIONS]
        assert positions == list(range(positions[0], positions[0] + 3)), (
            f"in the {where}, the Reference options are not next to each other, "
            f"in order: {options}"
        )


def test_help_keeps_the_other_options_in_order(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    in_usage, in_list = build_help(capsys, monkeypatch)
    assert in_list == BUILD_OPTIONS_IN_ORDER
    # The usage line shows -h by its short name.
    assert in_usage == BUILD_OPTIONS_IN_ORDER[1:]


# `strumbook BOOK [OUTPUT.pdf]` (issue #44): one command, no subcommands, no -o.

FORM = "strumbook BOOK [OUTPUT.pdf]"


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty current folder, apart from where the books are."""
    folder = tmp_path / "here"
    folder.mkdir()
    monkeypatch.chdir(folder)
    return folder


def songs_folder(parent: Path, name: str = "songs") -> Path:
    folder = parent / name
    folder.mkdir(parents=True)
    for song in FIXTURES.glob("*.cho"):
        shutil.copy(song, folder / song.name)
    return folder


def invoke(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[object, str]:
    """Run main, whether it returns a code or exits with one: (code, stderr)."""
    try:
        code: object = main(argv)
    except SystemExit as exit_:
        code = exit_.code
    return code, capsys.readouterr().err


def assert_one_line_error(code: object, err: str, *, form: bool = True) -> None:
    assert code not in (0, None), err
    assert "Traceback" not in err
    errors = [line for line in err.splitlines() if re.search(r"\berror: ", line)]
    assert len(errors) == 1, err
    if form:
        assert FORM in errors[0], err


def test_help_shows_the_one_form_and_no_subcommands(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COLUMNS", "200")
    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    assert "BOOK" in out
    assert "OUTPUT.pdf" in out
    assert "commands:" not in out
    assert "strumbook build" not in out
    assert "{build}" not in out
    assert "-o " not in out


def test_a_strumbook_file_builds_to_its_name_in_the_current_folder(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, name="carols.strumbook.toml")
    code, err = invoke([str(book)], capsys)
    assert code == 0, err
    assert PdfReader(here / "carols.pdf").pages
    assert [p.name for p in here.iterdir()] == ["carols.pdf"]
    # Not beside the StrumBook file, which may be in a collection's repository.
    assert list(book.parent.glob("*.pdf")) == []


@pytest.mark.parametrize("slash", ["", "/"])
def test_a_folder_builds_to_its_name_in_the_current_folder(
    slash: str, here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = songs_folder(tmp_path / "elsewhere")
    code = main([str(folder) + slash])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert PdfReader(here / "songs.pdf").pages
    assert [p.name for p in here.iterdir()] == ["songs.pdf"]
    assert list(folder.parent.glob("*.pdf")) == []
    assert "Wrote songs.pdf" in captured.out


def test_a_relative_folder_builds_to_its_name(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs_folder(here)
    code, err = invoke(["songs"], capsys)
    assert code == 0, err
    assert PdfReader(here / "songs.pdf").pages


@pytest.mark.parametrize("book", [".", "./"])
def test_the_current_folder_as_the_book_is_named_after_the_folder(
    book: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = songs_folder(tmp_path, "carols")
    monkeypatch.chdir(folder)
    code, err = invoke([book], capsys)
    assert code == 0, err
    assert PdfReader(folder / "carols.pdf").pages
    assert not (folder / ".pdf").exists()
    assert sorted(p.name for p in folder.glob("*.pdf")) == ["carols.pdf"]


def test_a_folder_named_build_is_an_ordinary_book(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs_folder(here, "build")
    code, err = invoke(["build"], capsys)
    assert code == 0, err
    assert PdfReader(here / "build.pdf").pages
    code, err = invoke(["build", "named.pdf"], capsys)
    assert code == 0, err
    assert PdfReader(here / "named.pdf").pages


def test_an_existing_pdf_is_overwritten(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = songs_folder(tmp_path)
    (here / "songs.pdf").write_bytes(b"old")
    code, err = invoke([str(folder)], capsys)
    assert code == 0, err
    assert PdfReader(here / "songs.pdf").pages
    out = tmp_path / "chosen.pdf"
    out.write_bytes(b"old")
    code, err = invoke([str(folder), str(out)], capsys)
    assert code == 0, err
    assert PdfReader(out).pages


@pytest.mark.parametrize("name", ["book.PDF", "Book.Pdf"])
def test_the_pdf_extension_may_be_in_any_case(
    name: str, here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, err = invoke([str(songs_folder(tmp_path)), name], capsys)
    assert code == 0, err
    assert PdfReader(here / name).pages


@pytest.mark.parametrize(
    "name", ["book", "book.txt", "book.pdf.txt", "book.pdfx", "book.strumbook.toml"]
)
def test_an_output_not_ending_in_pdf_is_an_error_and_writes_nothing(
    name: str, here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = songs_folder(tmp_path)
    code, err = invoke([str(folder), name], capsys)
    assert_one_line_error(code, err)
    assert ".pdf" in err
    assert list(here.iterdir()) == []


def test_a_strumbook_file_is_not_overwritten_by_a_slip(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = write_book(tmp_path, name="a.strumbook.toml")
    second = write_book(tmp_path, name="b.strumbook.toml", title="Second")
    before = second.read_text(encoding="utf-8")
    code, err = invoke([str(first), str(second)], capsys)
    assert_one_line_error(code, err)
    assert second.read_text(encoding="utf-8") == before
    assert list(here.iterdir()) == []


def test_the_old_build_command_fails_on_the_output_before_finding_the_book(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, name="carols.strumbook.toml")
    before = book.read_text(encoding="utf-8")
    code, err = invoke(["build", str(book)], capsys)
    assert_one_line_error(code, err)
    assert "no StrumBook file or folder called" not in err
    assert book.read_text(encoding="utf-8") == before
    assert list(here.iterdir()) == []


@pytest.mark.parametrize("argv", [[], ["--chords", "off"], ["--title", "Carols"]])
def test_no_book_is_an_error(
    argv: list[str], here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, err = invoke(argv, capsys)
    assert_one_line_error(code, err)
    assert list(here.iterdir()) == []


@pytest.mark.parametrize(
    "extra", [["extra"], ["extra", "more"], ["extra.pdf", "--chords", "off"]]
)
def test_more_than_two_arguments_is_an_error(
    extra: list[str], here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = songs_folder(tmp_path)
    code, err = invoke([str(folder), "book.pdf", *extra], capsys)
    assert_one_line_error(code, err)
    assert list(here.iterdir()) == []


@pytest.mark.parametrize("flag", ["-o", "--output"])
@pytest.mark.parametrize("before", [False, True])
def test_the_output_option_is_gone(
    flag: str,
    before: bool,
    here: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = str(songs_folder(tmp_path))
    out = str(tmp_path / "out.pdf")
    argv = [flag, out, folder] if before else [folder, flag, out]
    code, err = invoke(argv, capsys)
    assert_one_line_error(code, err, form=False)
    assert not (tmp_path / "out.pdf").exists()
    assert list(here.iterdir()) == []


@pytest.mark.parametrize("with_output", [False, True])
def test_a_missing_book_keeps_its_error(
    with_output: bool, here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["nowhere", *(["x.pdf"] if with_output else [])]
    code, err = invoke(argv, capsys)
    assert code == 1, err
    assert "error: there's no StrumBook file or folder called nowhere" in err
    assert "Traceback" not in err
    assert list(here.iterdir()) == []


def test_options_still_work_with_the_output_in_either_place(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = str(songs_folder(tmp_path))
    code, err = invoke(["--title", "First", folder, "a.pdf", "--chords", "off"], capsys)
    assert code == 0, err
    assert PdfReader(here / "a.pdf").metadata.title == "First"


def test_no_doc_makefile_or_workflow_uses_the_old_command() -> None:
    root = Path(__file__).resolve().parents[1]
    skipped = {root / "docs" / "adr" / "0003-strumbook-files.md"}
    files = [
        *root.glob("*.md"),
        root / "Makefile",
        *root.glob("docs/**/*.md"),
        *root.glob(".github/**/*"),
    ]
    old = re.compile(r"strumbook build|strumbook\b[^\n]*\s(-o|--output)\b")
    found = [
        f"{path.relative_to(root)}:{n}: {line.strip()}"
        for path in files
        if path.is_file() and path not in skipped
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if old.search(line)
    ]
    assert found == []
