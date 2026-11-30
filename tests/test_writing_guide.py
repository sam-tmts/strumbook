"""Issue #26: the writing guide, and StrumBook's own words brought in line with it.

Every message says what went wrong, where and what to do next, in the guide's words.
The wording is the agreed "After" column of .work/issue-26/plan.md; these tests check
the key phrase of each, not whole strings where a name or an operating system's
reason varies. Fixture carols and synthetic songs only; git is a local bare repo."""

import re
import shutil
from pathlib import Path

import pytest
from book_helpers import (
    ADDRESS,
    FULL_BOOK,
    Remote,
    git_source,
    redirect,
    run,
    write_book,
    write_songs,
)
from pdf_helpers import FIXTURES, book_map
from pypdf import PdfReader

from strumbook.cli import main

ROOT = Path(__file__).resolve().parents[1]
NAME = "carols.strumbook.toml"
SONG = "{title:Mango}\n[F]Sing a [Zq9]song\n"


def invoke(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[object, str]:
    """Run main, whether it returns a code or exits with one: (code, stderr)."""
    try:
        code: object = main(argv)
    except SystemExit as exit_:
        code = exit_.code
    return code, capsys.readouterr().err


def message(err: str, kind: str = "error") -> str:
    """The one `error: ` (or `warning: `) line, as one string."""
    lines = [ln for ln in err.splitlines() if re.search(rf"\b{kind}: ", ln)]
    assert len(lines) == 1, err
    assert "Traceback" not in err
    return lines[0].split(f"{kind}: ", 1)[1]


def book_error(tmp_path: Path, capsys: pytest.CaptureFixture[str], **parts: str) -> str:
    """Build a StrumBook file named carols.strumbook.toml that fails: its message."""
    book = write_book(tmp_path, name=NAME, **parts)
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert code == 1, err
    assert not out.exists()
    return message(err)


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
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


def has_all(text: str, *phrases: str) -> None:
    for phrase in phrases:
        assert phrase in text, f"{phrase!r} not in {text!r}"


# 1. The guide, and the links to it.


def test_the_writing_guide_exists_and_is_titled() -> None:
    guide = ROOT / "docs" / "writing-guide.md"
    assert guide.is_file(), "docs/writing-guide.md does not exist"
    assert guide.read_text(encoding="utf-8").startswith("# Writing guide")


@pytest.mark.parametrize("where", ["CLAUDE.md", "docs/developer-guide.md"])
def test_the_guide_is_linked_from(where: str) -> None:
    text = (ROOT / where).read_text(encoding="utf-8")
    assert "writing-guide.md" in text, f"{where} doesn't link to the writing guide"


def test_claude_md_links_the_guide_under_rules() -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    _, _, rules = text.partition("\n## Rules")
    assert "writing-guide.md" in rules.split("\n## ")[0]


# 2. The command line.


def test_no_book_says_what_to_give(capsys: pytest.CaptureFixture[str]) -> None:
    code, err = invoke([], capsys)
    assert code not in (0, None)
    has_all(
        message(err),
        "no StrumBook file or folder given: write strumbook BOOK [OUTPUT.pdf]",
    )


def test_too_many_names_says_to_quote_a_name_with_spaces(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = songs_folder(tmp_path)
    code, err = invoke([str(folder), "a.pdf", "b.pdf"], capsys)
    assert code not in (0, None)
    text = message(err)
    has_all(text, "too many names (", "put a name with spaces in quotes")
    has_all(text, "and write strumbook BOOK [OUTPUT.pdf]")
    assert "too many arguments" not in text


def test_an_output_without_pdf_says_what_it_needs(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, err = invoke([str(songs_folder(tmp_path)), "book.txt"], capsys)
    assert code not in (0, None)
    has_all(
        message(err),
        "the book's file name, book.txt, needs to end in .pdf: ",
        "write strumbook BOOK [OUTPUT.pdf]",
    )


def test_a_set_list_of_a_folder_says_what_to_do_instead(
    here: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs_folder(here, "carols")
    code, err = invoke(["carols", "--type", "set-list"], capsys)
    assert code == 1, err
    has_all(
        message(err),
        "carols/ is a folder, and a set list needs a StrumBook file that lists its "
        "sets",
        "use --type song-library",
        "[[songs.set]] tables",
    )


def test_a_missing_book_says_what_was_looked_for_and_what_to_check(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, err = invoke(["nowhere"], capsys)
    assert code == 1, err
    text = message(err)
    has_all(
        text, "there's no StrumBook file or folder called nowhere", "check the name"
    )
    assert "no such folder" not in text
    assert list(here.iterdir()) == []


def test_a_folder_with_no_songs_says_where_to_look(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "carols").mkdir()
    code, err = invoke(["carols"], capsys)
    assert code == 1, err
    text = message(err)
    has_all(
        text,
        "no songs in carols/ (StrumBook reads files ending in .cho). ",
        "If they're in a folder inside it, point StrumBook there instead.",
    )
    assert text.endswith(".")  # two sentences end with a full stop
    assert "no .cho files" not in text


def test_repeated_reference_charts_warn_in_the_guides_words(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    code, err = invoke(
        [str(FIXTURES), str(out), "--reference-charts", "GCEA,GCEA"], capsys
    )
    assert code == 0, err
    has_all(
        message(err, "warning"),
        "reference-charts lists GCEA twice: the book has one chart for it",
    )


def test_a_bad_reference_charts_value_lists_the_tunings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    code, err = invoke([str(FIXTURES), str(out), "--reference-charts", "x"], capsys)
    assert code not in (0, None)
    has_all(
        err,
        "'x' isn't a list of tunings: use GCEA, ukulele, DGBE or baritone, "
        "separated by commas, such as GCEA,DGBE",
    )


# 3. --help.


def help_text(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> tuple[str, str]:
    """(the help as printed, the help with its wrapping undone)."""
    monkeypatch.setenv("COLUMNS", "200")
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    return out, " ".join(out.split())


def test_help_keeps_the_usage_line_and_says_chord_shapes(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    out, flat = help_text(capsys, monkeypatch)
    assert out.startswith("usage: strumbook")
    assert "BOOK [OUTPUT.pdf]" in flat
    has_all(flat, "include chord shapes beside each song")
    assert "diagram" not in flat.lower()


def test_help_names_the_tunings_standard_and_baritone(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, flat = help_text(capsys, monkeypatch)
    has_all(
        flat,
        "the tuning for chord shapes: GCEA or ukulele for standard (the default), "
        "or DGBE or baritone, in any case",
    )


def test_help_has_our_own_words_for_help_and_version(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, flat = help_text(capsys, monkeypatch)
    has_all(flat, "-h, --help show this help", "--version show StrumBook's version")
    for old in ["show program's", "help message and exit", "version number and exit"]:
        assert old not in flat


@pytest.mark.parametrize(
    "phrase",
    [
        "Build a book for a tablet: strumbook BOOK [OUTPUT.pdf].",
        "BOOK is a StrumBook file (.strumbook.toml) or a folder of songs (.cho files).",
        "Options here override the StrumBook file's [build] settings.",
        (
            "where to write the book (default: the StrumBook file's or folder's "
            "name, ending .pdf, in the folder you're in)"
        ),
        (
            "song-library (every song, A to Z; the default) or set-list (songs in "
            "the order you'll play them). The defaults below are a song library's."
        ),
        "(default on; off in a set list)",
        "include Reference at the back: chord shapes and the notes in each chord",
        (
            "include a page before each set in a set list (default: on when it has "
            "two or more sets, or spares)"
        ),
        (
            "tags let screen readers read the book aloud (default on); off roughly "
            "halves the file size"
        ),
    ],
)
def test_help_uses_the_guides_words(
    phrase: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, flat = help_text(capsys, monkeypatch)
    assert phrase in flat


def test_argparses_own_messages_stay(capsys: pytest.CaptureFixture[str]) -> None:
    code, err = invoke(["--tuning", "x", "songs"], capsys)
    assert code == 2
    assert "usage:" in err
    assert "invalid choice" in err


# 4. Errors from reading a StrumBook file start with its file name (Q2).


def test_a_book_without_a_title_names_the_file_and_says_what_to_add(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = tmp_path / NAME
    book.write_text(f"[sources.carols]\npath = '{FIXTURES}'\n[songs]\n", "utf-8")
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 1, err
    text = message(err)
    assert text.startswith(f"{NAME}: ")
    has_all(text, 'the book needs a title: add title = "…" under [book]')


def test_an_unknown_type_names_the_file_the_table_and_the_choices(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(tmp_path, capsys, book='type = "x"')
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        '[book] type "x" isn\'t a type of book: use "song-library" or "set-list"',
    )


def test_an_include_of_an_unknown_collection_says_what_to_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(tmp_path, capsys, songs='include = ["x"]')
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        '[songs] include names "x", but there\'s no [sources.x]: check the spelling',
    )


def test_a_collection_with_neither_path_nor_git_says_what_each_is_for(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(tmp_path, capsys, sources="[sources.carols]\nlink = 'x'\n")
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "[sources.carols] needs path = ",
        " for a folder on your computer, or git = ",
        " for a Git repository, but not both",
    )


def test_a_missing_collection_folder_says_how_a_path_is_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(
        tmp_path, capsys, sources="[sources.carols]\npath = 'no-such-folder'\n"
    )
    assert text.startswith(f"{NAME}: ")
    has_all(text, "[sources.carols] path: there's no folder ")
    assert text.endswith(". A path is relative to the StrumBook file.")


def test_a_collection_without_songs_says_what_is_read_and_how_to_point_at_more(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    text = book_error(tmp_path, capsys, sources=f"[sources.carols]\npath = '{empty}'\n")
    assert text.startswith(f"{NAME}: ")
    assert text.endswith('set folder = "…"'), text  # no full stop after a setting
    has_all(
        text,
        "no songs in ",
        " ([sources.carols]); StrumBook reads files ending in .cho. ",
        "If they're in a folder inside it, set folder = ",
    )


def test_a_pick_without_a_collection_gives_an_example(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(tmp_path, capsys, songs='pick = ["nonsense"]')
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        '[songs] pick: "nonsense" needs the collection\'s name, a colon and the '
        'song\'s file name without .cho, such as "carols:Silent Night"',
    )


def test_a_pick_of_a_missing_song_says_what_file_and_suggests_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(tmp_path, capsys, songs='pick = ["carols:away in a manger"]')
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "[songs] pick: there's no away in a manger.cho in [sources.carols]",
        'did you mean "Away In A Manger"?',
    )


def test_an_exclude_of_a_missing_song_warns_with_the_file_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(
        tmp_path,
        name=NAME,
        songs='include = "all"\nexclude = ["carols:away in a manger"]',
    )
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 0, err
    text = message(err, "warning")
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "[songs] exclude: there's no away in a manger.cho in [sources.carols], so "
        "nothing was left out",
        'did you mean "Away In A Manger"?',
    )


def test_an_unknown_key_warns_with_the_file_name_and_says_to_check_spelling(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, name=NAME, book='colour = "red"')
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 0, err
    text = message(err, "warning")
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "[book] colour isn't a setting StrumBook knows, so it was ignored: "
        "check the spelling",
    )


def test_toml_errors_name_the_file_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = tmp_path / NAME
    book.write_text("[book\ntitle = = 'x'\n", encoding="utf-8")
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 1, err
    text = message(err)
    assert text.startswith((f"{NAME}, line ", f"{NAME}: "))
    assert text.count(NAME) == 1


def test_a_file_not_saved_as_utf_8_says_what_to_do_and_names_it_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = tmp_path / NAME
    book.write_bytes(b'[book]\ntitle = "Caf\xe9"\n')
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 1, err
    text = message(err)
    has_all(text, f"{NAME} isn't saved as UTF-8 text: save it as UTF-8 in your text")
    assert text.count(NAME) == 1


def test_a_song_file_problem_names_the_song_file_not_the_strumbook_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_songs(tmp_path / "songs", {"Good": SONG})
    (folder / "Bad.cho").write_bytes(b"{title:Bad}\n[G]Caf\xe9\n")
    book = write_book(
        tmp_path,
        name=NAME,
        sources=f"[sources.carols]\npath = '{folder}'\n",
    )
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    lines = [ln for ln in err.splitlines() if "Bad.cho" in ln]
    assert lines, (code, err)
    has_all(
        lines[0],
        "Bad.cho isn't saved as UTF-8 text: save it as UTF-8 in your text editor",
    )
    assert NAME not in lines[0]


def test_a_song_warning_names_the_song_not_the_strumbook_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_songs(tmp_path / "songs", {"Mango": SONG + "{frobnicate: x}\n"})
    book = write_book(
        tmp_path, name=NAME, sources=f"[sources.carols]\npath = '{folder}'\n"
    )
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 0, err
    warnings = [ln for ln in err.splitlines() if ln.startswith("warning: ")]
    assert len(warnings) == 2, err
    assert all(NAME not in ln for ln in warnings)


# 5. Songs: shapes and directives.


def test_a_missing_chord_shape_says_what_stays(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_songs(tmp_path / "songs", {"Mango": SONG})
    code, err = invoke([str(folder), str(tmp_path / "b.pdf")], capsys)
    assert code == 0, err
    warnings = [ln for ln in err.splitlines() if ln.startswith("warning: ")]
    assert len(warnings) == 1, err
    has_all(
        warnings[0],
        "warning: Mango: no chord shape for Zq9, so it has no diagram; "
        "its name stays in the lyrics",
    )


def test_one_unknown_directive_names_the_song_and_says_it_was_left_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_songs(
        tmp_path / "songs", {"Mango": "{title:Mango}\n{frobnicate: x}\n[G]La\n"}
    )
    code, err = invoke([str(folder), str(tmp_path / "b.pdf")], capsys)
    assert code == 0, err
    warnings = [ln for ln in err.splitlines() if ln.startswith("warning: ")]
    assert len(warnings) == 1, err
    has_all(
        warnings[0],
        "Mango: StrumBook doesn't know {frobnicate}, so it left it out",
    )
    assert "skipped" not in warnings[0]


def test_unknown_directives_in_many_songs_say_where_they_start(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_songs(
        tmp_path / "songs",
        {
            "Apple": "{title:Apple}\n{frobnicate: x}\n[G]La\n",
            "Mango": "{title:Mango}\n{frobnicate: y}\n[G]La\n",
        },
    )
    code, err = invoke([str(folder), str(tmp_path / "b.pdf")], capsys)
    assert code == 0, err
    warnings = [ln for ln in err.splitlines() if ln.startswith("warning: ")]
    assert len(warnings) == 1, err
    has_all(
        warnings[0],
        "{frobnicate} in 2 songs, starting with Apple: StrumBook doesn't know it, "
        "so it left it out",
    )


# 6. Git collections: the file name first, then what to do (Q2).


def test_an_address_git_cannot_use_says_what_to_use_instead(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(
        tmp_path, capsys, sources="[sources.carols]\ngit = 'ftp://example.test/x.git'\n"
    )
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        '[sources.carols] git: StrumBook can\'t use "ftp://example.test/x.git": '
        "use an https:// or ssh address, such as https://github.com/you/songs.git",
    )


@pytest.mark.usefixtures("isolated_home")
def test_a_download_that_fails_says_what_git_said_and_what_to_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    redirect(monkeypatch, {ADDRESS: tmp_path / "nowhere.git"})
    text = book_error(tmp_path, capsys, sources=git_source())
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "can't download [sources.carols] from ",
        "(git said: ",
        "): check the address and your internet connection",
    )


@pytest.mark.usefixtures("isolated_home")
def test_a_git_collection_without_git_says_how_to_get_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = Remote.create(tmp_path / "github")
    repo.commit_carols()
    redirect(monkeypatch, {ADDRESS: repo.bare})
    empty = tmp_path / "empty-path"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    text = book_error(tmp_path, capsys, sources=git_source())
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "collections in a Git repository need git installed: get it from "
        "https://git-scm.com",
    )


@pytest.mark.usefixtures("isolated_home")
def test_a_pin_git_cannot_find_says_what_to_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = Remote.create(tmp_path / "github")
    repo.commit_carols()
    redirect(monkeypatch, {ADDRESS: repo.bare})
    text = book_error(
        tmp_path, capsys, sources=git_source(extra='pin = "no-such-tag"\n')
    )
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        '[sources.carols]: can\'t find pin "no-such-tag" in ',
        "(git said: ",
        "): check the commit or tag",
    )


# 7. Rendering.


def test_an_image_of_the_wrong_kind_says_what_to_save_it_as(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "pic.txt").write_bytes(b"Just some notes.")
    text = book_error(tmp_path, capsys, book='image = "pic.txt"')
    has_all(
        text,
        "[book] image ",
        " isn't a PNG, JPEG or SVG picture: save it as one of those",
    )


def test_a_book_that_cannot_be_written_says_where(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    out.mkdir()  # a folder is in the way
    code, err = invoke([str(FIXTURES), str(out)], capsys)
    assert code == 1, err
    has_all(message(err), "can't write the book to ")


def test_a_layout_failure_says_it_is_a_bug_and_where_to_report_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import typst

    class Failure(typst.TypstError):
        message = "synthetic layout failure"
        hints: tuple[str, ...] = ()
        trace: tuple[str, ...] = ()

    def broken(*args: object, **kwargs: object) -> bytes:
        raise Failure("synthetic layout failure")

    monkeypatch.setattr(typst, "compile", broken)
    out = tmp_path / "book.pdf"
    code, err = invoke([str(FIXTURES), str(out)], capsys)
    assert code == 1, err
    text = message(err)
    has_all(
        text,
        "StrumBook couldn't lay out the book (Typst said: ",
        "That's a bug in StrumBook: please report it at "
        "https://github.com/sam-tmts/strumbook/issues",
    )
    assert text.endswith("/issues")  # no full stop after an address
    assert not out.exists()


# 7b. Review follow-ups.


def test_a_set_list_of_a_missing_name_is_not_called_a_folder(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, err = invoke(["nowhere", "--type", "set-list"], capsys)
    assert code == 1, err
    text = message(err)
    has_all(text, "there's no StrumBook file or folder called nowhere: check the name")
    assert "is a folder" not in text
    assert list(here.iterdir()) == []


def test_a_collection_that_is_not_a_table_says_what_it_must_be(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(tmp_path, capsys, sources='[sources]\ncarols = "x"\n')
    assert text.startswith(f"{NAME}: ")
    has_all(text, '[sources.carols] must be a table of settings, such as path = "…"')


def test_a_bad_collection_name_gives_an_example(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = book_error(
        tmp_path, capsys, sources=f"[sources.Carols_1]\npath = '{FIXTURES}'\n"
    )
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "[sources.Carols_1]: a collection's name can use only lower-case letters, "
        "digits and hyphens, such as [sources.carols-1]",
    )


def test_sources_that_is_not_a_table_says_how_to_write_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = tmp_path / NAME
    book.write_text(
        'sources = "x"\n[book]\ntitle = "T"\n[songs]\ninclude = "all"\n', "utf-8"
    )
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 1, err
    text = message(err)
    assert text.startswith(f"{NAME}: ")
    has_all(
        text,
        "sources must be a table: write a [sources.NAME] table for each collection",
    )


SET_LIST = 'type = "set-list"'


def test_a_sets_songs_that_are_not_a_list_name_the_set_in_double_quotes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sets = '[[songs.set]]\nname = "Set 1"\nsongs = "x"\n'
    text = book_error(tmp_path, capsys, book=SET_LIST, songs=sets)
    assert text.startswith(f"{NAME}: ")
    has_all(text, '[songs] set "Set 1" songs must be a list')
    assert "'Set 1'" not in text


def test_a_missing_song_in_a_set_names_the_set_in_double_quotes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sets = '[[songs.set]]\nname = "Set 1"\nsongs = ["carols:Nope"]\n'
    text = book_error(tmp_path, capsys, book=SET_LIST, songs=sets)
    assert text.startswith(f"{NAME}: ")
    has_all(text, '[songs] set "Set 1": there\'s no Nope.cho')
    assert "'Set 1'" not in text


def test_a_link_with_a_bad_address_is_in_double_quotes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    link = 'links = [{ label = "Lbl", url = "ftp://example.test/x" }]'
    text = book_error(tmp_path, capsys, book=link)
    has_all(
        text,
        '[book] link "Lbl": "ftp://example.test/x" isn\'t an http:// or https:// '
        "address",
    )
    assert "'" not in text.replace("isn't", "")


@pytest.mark.parametrize(
    "line",
    [
        "git = https://user:SECRET@example.com/x.git",
        "git: https://user:SECRET@example.com/x.git",
    ],
)
def test_a_slip_with_sign_in_details_says_what_to_do_and_hides_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str
) -> None:
    book = tmp_path / NAME
    book.write_text(f'[book]\ntitle = "T"\n\n[sources.a]\n{line}\n', "utf-8")
    code, err = run(book, tmp_path / "b.pdf", capsys=capsys)
    assert code == 1, err
    has_all(message(err), "take them out, and git will ask for them")
    assert "SECRET" not in err


# 8. Words in the book.


def flat_page(reader: PdfReader, number: int) -> str:
    return " ".join(reader.pages[number].extract_text().split())


@pytest.fixture(scope="module")
def carols_book(tmp_path_factory: pytest.TempPathFactory) -> PdfReader:
    out = tmp_path_factory.mktemp("book") / "carols.pdf"
    assert main([str(FIXTURES), str(out)]) == 0
    return PdfReader(out)


def test_the_title_page_names_the_tuning_in_lower_case(carols_book: PdfReader) -> None:
    title = flat_page(carols_book, 0)
    assert "Chord shapes: standard ukulele (GCEA)" in title
    assert "Standard ukulele" not in title


def test_the_title_page_says_what_the_reference_adds_without_the_article(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    code, err = invoke(
        [str(FIXTURES), str(out), "--reference-charts", "GCEA,DGBE"], capsys
    )
    assert code == 0, err
    title = flat_page(PdfReader(out), 0)
    has_all(
        title,
        "Chord shapes: standard ukulele (GCEA), with baritone (DGBE) in Reference",
    )
    assert "in the Reference" not in title


def test_a_baritone_book_names_its_tuning_in_lower_case(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.pdf"
    code, err = invoke([str(FIXTURES), str(out), "--tuning", "baritone"], capsys)
    assert code == 0, err
    title = flat_page(PdfReader(out), 0)
    assert re.search(r"Chord shapes: baritone ukulele \(DGBE\)", title), title


def test_the_reference_notes_page_has_the_agreed_sub_heading(
    carols_book: PdfReader,
) -> None:
    pages = book_map(carols_book).pages_of("Reference")
    text = flat_page(carols_book, pages[1])
    has_all(text, "The notes in each chord, counted up from its root, which is 1")
    assert "The notes that make each chord" not in text
    assert "Notes in each chord" in text  # the page's own heading stays


def test_the_about_page_describes_the_typeface_without_easy(
    carols_book: PdfReader,
) -> None:
    about = flat_page(carols_book, len(carols_book.pages) - 1)
    has_all(
        about,
        "Atkinson Hyperlegible Set the words, in a typeface the Braille Institute "
        "made for clear reading",
    )
    assert "easy" not in about


def test_the_words_that_stay_the_same_stay_the_same(carols_book: PdfReader) -> None:
    pages = book_map(carols_book)
    assert pages.titles == FULL_BOOK  # bookmarks are unchanged
    about = flat_page(carols_book, len(carols_book.pages) - 1)
    has_all(
        about,
        "ABOUT THIS BOOK How it was made",
        "Typst Laid out the pages",
        "StrumBook Built this book on",
    )
    credits = flat_page(carols_book, pages.first_page("Credits"))
    has_all(credits, "CREDITS Words and music")
    reference = flat_page(carols_book, pages.first_page("Reference"))
    has_all(reference, "REFERENCE Chord shapes Standard (GCEA)")
