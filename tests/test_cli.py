"""Observable CLI behaviour, not implementation details."""

import re
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest

from strumbook.cli import main


def test_help_describes_current_capability(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    output = capsys.readouterr()
    assert "usage: strumbook" in output.out
    assert "--version" in output.out
    assert "build" in output.out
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


def test_no_arguments_shows_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: strumbook" in capsys.readouterr().out


def test_unknown_arguments_fail(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--not-a-real-option"])
    assert exc.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["build"],
        ["build", "songs"],
        ["build", "songs", "-o", "book.pdf", "--mid-word-chords", "sideways"],
        ["build", "songs", "-o", "book.pdf", "--pdf-tags", "maybe"],
    ],
)
def test_build_usage_errors(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code == 2
    assert "usage:" in capsys.readouterr().err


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

# Every option of `strumbook build`, in the order --help lists them.
BUILD_OPTIONS_IN_ORDER = [
    "--help",
    "--output",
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
    """The long options in `build --help`: (usage line, options list), in order.

    Options are whole tokens: argparse wraps the usage line, and `--reference`
    is a prefix of the other two.
    """
    monkeypatch.setenv("COLUMNS", "80")
    with pytest.raises(SystemExit) as exc:
        main(["build", "--help"])
    assert exc.value.code == 0
    text = capsys.readouterr().out
    usage, _, rest = text.partition("\n\n")
    assert usage.startswith("usage: strumbook build")
    options_section = rest.split("\noptions:\n", 1)[1]
    in_usage = re.findall(r"(?<![\w-])--[a-z][a-z-]*", usage)
    in_list = [
        match
        for line in options_section.splitlines()
        if re.match(r"  -", line)
        for match in re.findall(r"(?<![\w-])--[a-z][a-z-]*", line.split("  ")[1])
    ]
    return in_usage, in_list


def test_build_help_lists_the_reference_options_together(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    in_usage, in_list = build_help(capsys, monkeypatch)
    for where, options in (("usage line", in_usage), ("options list", in_list)):
        positions = [options.index(name) for name in REFERENCE_OPTIONS]
        assert positions == list(range(positions[0], positions[0] + 3)), (
            f"in the {where}, the Reference options are not next to each other, "
            f"in order: {options}"
        )


def test_build_help_keeps_the_other_options_in_order(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    in_usage, in_list = build_help(capsys, monkeypatch)
    assert in_list == BUILD_OPTIONS_IN_ORDER
    # The usage line shows -h and -o by their short names.
    assert in_usage == BUILD_OPTIONS_IN_ORDER[2:]
