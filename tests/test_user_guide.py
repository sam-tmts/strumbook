"""Issue #27: the user guide in docs/user, its examples, and the README as a front door.

The reference must name every option and StrumBook file key the code knows; the three
example files must read without warnings; and nothing may still point at the old
docs/strumbook-files.md or the old books/ folder. Synthetic songs only, and no network:
`fetch` is replaced by a folder of invented songs with the real collection's file names.
"""

import re
import tomllib
from pathlib import Path

import pytest
from book_helpers import assert_clean_error, run

from strumbook import bookfile
from strumbook.bookfile import read_book_file
from strumbook.cli import main

ROOT = Path(__file__).resolve().parents[1]
USER = ROOT / "docs" / "user"
EXAMPLES = USER / "examples"
REFERENCE = USER / "reference.md"
COLLECTION = "https://github.com/pathawks/Christmas-Songs"
PIN = "263d5ce46d6569b6163b4a516874a203972b2b5b"
EXAMPLE_NAMES = [
    "christmas.strumbook.toml",
    "christmas-baritone.strumbook.toml",
    "carols-night.strumbook.toml",
]

# The .cho file names in the collection at PIN.
COLLECTION_SONGS = [
    "Angels From The Realms Of Glory",
    "Angels We Have Heard On High",
    "As With Gladness Men of Old",
    "Away In A Manger",
    "Bring A Torch Jeannette Isabella",
    "First Nowell",
    "Friendly Beasts",
    "God Rest Ye Merry Gentlemen",
    "Good Christian Friends Rejoice",
    "Hark the Herald Angels Sing",
    "Holly And The Ivy",
    "I Am So Glad On Christmas Eve",
    "I Heard The Bells On Christmas Day",
    "In Dulci Jubilo",
    "It Came Upon The Midnight Clear",
    "Joy To The World",
    "Lo How A Rose Eer Blooming",
    "O Come All Ye Faithful",
    "O Come O Come Emmanuel",
    "O Holy Night",
    "O How Joyfully",
    "O Little Town Of Bethlehem",
    "See Amid The Winters Snow",
    "Silent Night",
    "Snow Lay On The Ground",
    "We Three Kings",
    "What Child Is This",
    "While Shepherds Watched Their Flocks",
]
SET_LIST_SONGS = [
    "O Come All Ye Faithful",
    "Hark the Herald Angels Sing",
    "While Shepherds Watched Their Flocks",
    "Away In A Manger",
    "God Rest Ye Merry Gentlemen",
    "O Little Town Of Bethlehem",
    "Silent Night",
    "We Three Kings",
    "Holly And The Ivy",
    "Joy To The World",
    "First Nowell",
    "Good Christian Friends Rejoice",
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def toml_of(name: str) -> dict:
    with (EXAMPLES / name).open("rb") as stream:
        return tomllib.load(stream)


@pytest.fixture
def offline_collection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Replace the git fetch with invented songs named as in the real collection."""
    folder = tmp_path / "collection"
    folder.mkdir()
    for name in COLLECTION_SONGS:
        (folder / f"{name}.cho").write_text(
            f"{{title: {name}}}\n[C]La la [G]la, la [C]la\n", encoding="utf-8"
        )
    calls: list[tuple] = []

    def fake_fetch(name: str, url: str, pin: str | None) -> tuple[Path, list[str]]:
        calls.append((name, url, pin))
        return folder, []

    monkeypatch.setattr(bookfile, "fetch", fake_fetch)
    return calls


# --- The reference names every option and key -------------------------------------


def help_options(capsys: pytest.CaptureFixture[str]) -> list[str]:
    with pytest.raises(SystemExit):
        main(["--help"])
    text = capsys.readouterr().out
    names = re.findall(r"^\s+(?:-\w, )?(--[a-z][a-z-]*)", text, re.MULTILINE)
    return [n for n in dict.fromkeys(names) if n not in {"--help", "--version"}]


def test_the_reference_exists() -> None:
    assert REFERENCE.is_file(), "docs/user/reference.md is missing"


def test_the_reference_names_every_command_line_option(
    capsys: pytest.CaptureFixture[str],
) -> None:
    options = help_options(capsys)
    assert {"--title", "--tuning", "--credits", "--pdf-tags"} <= set(options)
    text = read_text(REFERENCE)
    missing = [o for o in options if f"`{o}`" not in text]
    assert not missing, f"add these to docs/user/reference.md in backticks: {missing}"


def test_the_reference_names_every_table_and_key() -> None:
    keys = {
        *bookfile._BOOK_KEYS,
        *bookfile._LINK_KEYS,
        *bookfile._SOURCE_KEYS,
        *bookfile._SONGS_KEYS,
        *bookfile._SET_KEYS,
        *bookfile.TYPES["song-library"],
    }
    tables = {
        "[book]",
        "[sources.<name>]",
        "[songs]",
        "[[songs.set]]",
    }
    text = read_text(REFERENCE)
    missing = sorted(w for w in keys | tables if f"`{w}`" not in text)
    assert not missing, f"add these to docs/user/reference.md in backticks: {missing}"


def test_the_reference_says_credits_off_is_credits_false() -> None:
    text = read_text(REFERENCE)
    assert "--credits off" in text
    assert "credits = false" in text


def test_the_reference_shows_no_on_or_off_as_a_setting_value() -> None:
    text = read_text(REFERENCE)
    heading = re.search(r"^(#+) Settings\s*$", text, re.MULTILINE)
    assert heading, "the reference has no Settings heading under [book]"
    rest = text[heading.end() :]
    end = re.search(rf"^#{{1,{len(heading.group(1))}}} ", rest, re.MULTILINE)
    section = rest[: end.start()] if end else rest
    cells = [
        c.strip(" `*")
        for line in section.splitlines()
        if line.lstrip().startswith("|")
        for c in line.strip().strip("|").split("|")
    ]
    assert cells, "the Settings section has no table"
    assert not [c for c in cells if c.lower() in {"on", "off"}]
    assert "true" in cells


# --- The overview ---------------------------------------------------------------


def test_the_overview_covers_installing_and_a_first_book() -> None:
    path = USER / "README.md"
    assert path.is_file(), "docs/user/README.md is missing"
    text = read_text(path)
    assert "macOS" in text
    assert "Windows" in text
    assert "reference.md" in text
    for name in EXAMPLE_NAMES:
        assert f"examples/{name}" in text, name


# --- The examples ---------------------------------------------------------------


@pytest.mark.parametrize("name", EXAMPLE_NAMES)
def test_an_example_reads_with_no_warnings(
    name: str, offline_collection: list[tuple]
) -> None:
    result = read_book_file(EXAMPLES / name)
    assert result.book.warnings == ()
    assert result.book.title
    assert offline_collection == [("carols", COLLECTION, PIN)]


@pytest.mark.parametrize("name", EXAMPLE_NAMES)
def test_an_example_pins_the_collection_and_links_to_it(name: str) -> None:
    sources = toml_of(name)["sources"]
    assert list(sources) == ["carols"]
    source = sources["carols"]
    assert source["git"] == COLLECTION
    assert re.fullmatch(r"[0-9a-f]{40}", source["pin"])
    assert source["pin"] == PIN
    assert source["link"].startswith("https://")
    assert set(source) == {"git", "pin", "link"}


@pytest.mark.parametrize("name", EXAMPLE_NAMES[:2])
def test_the_library_examples_hold_every_carol(
    name: str, offline_collection: list[tuple]
) -> None:
    result = read_book_file(EXAMPLES / name)
    assert result.type == "song-library"
    titles = [s.song.title for s in result.book.songs]
    assert sorted(titles) == sorted(COLLECTION_SONGS)
    assert result.book.sections == ()


def test_the_baritone_example_is_the_same_book_in_baritone(
    offline_collection: list[tuple],
) -> None:
    plain = read_book_file(EXAMPLES / EXAMPLE_NAMES[0])
    baritone = read_book_file(EXAMPLES / EXAMPLE_NAMES[1])
    assert baritone.settings.get("tuning") == "DGBE"
    assert "tuning" not in plain.settings
    assert toml_of(EXAMPLE_NAMES[1])["songs"] == toml_of(EXAMPLE_NAMES[0])["songs"]
    assert toml_of(EXAMPLE_NAMES[1])["book"]["tuning"] == "baritone"


def test_the_set_list_example_has_two_timed_sets_with_notes_and_spares(
    offline_collection: list[tuple],
) -> None:
    result = read_book_file(EXAMPLES / "carols-night.strumbook.toml")
    assert result.type == "set-list"
    sections = result.book.sections
    assert len(sections) == 3
    for section in sections[:2]:
        assert section.name
        assert section.running_time
        assert section.notes
        assert section.count > 0
    assert sections[2].count > 0  # the spares
    assert sum(s.count for s in sections) == len(SET_LIST_SONGS)
    titles = [s.song.title for s in result.book.songs]
    assert sorted(titles) == sorted(SET_LIST_SONGS)
    assert len(set(titles)) == len(titles)


def test_the_examples_use_only_the_documented_format() -> None:
    known = {
        "book": {
            "title",
            "type",
            "edition",
            "subtitle",
            "notes",
            "image",
            "links",
            *bookfile.TYPES["song-library"],
        },
        "sources": None,  # one table per source, checked below
        "songs": {"include", "pick", "exclude", "set", "spares"},
    }
    for name in EXAMPLE_NAMES:
        data = toml_of(name)
        assert set(data) <= set(known), name
        for table, keys in known.items():
            if keys is not None and table in data:
                assert set(data[table]) <= keys, (name, table)
        assert data["book"]["title"]
        assert data["sources"]
        for source_name, source in data["sources"].items():
            assert re.fullmatch(r"[a-z0-9-]+", source_name)
            assert set(source) <= {"path", "git", "pin", "folder", "link"}
            assert source["git"].startswith("https://")
            assert re.fullmatch(r"[0-9a-f]{40}", source["pin"])
            assert source["link"].startswith("https://")
        if data["book"].get("type") != "set-list":
            assert data["songs"]["include"] == "all"
        for table in data["songs"].get("set", []):
            assert set(table) <= bookfile._SET_KEYS, name


# --- make examples ----------------------------------------------------------------


def test_make_examples_builds_all_three_into_output_and_christmas_is_gone() -> None:
    makefile = read_text(ROOT / "Makefile")
    assert re.search(r"^examples:", makefile, re.MULTILINE)
    assert not re.search(r"^christmas:", makefile, re.MULTILINE)
    phony = re.search(r"^\.PHONY:(.*)$", makefile, re.MULTILINE)
    assert phony
    assert "examples" in phony.group(1).split()
    assert "christmas" not in phony.group(1).split()
    body = re.search(r"^examples:.*?\n((?:\t.*\n?)+)", makefile, re.MULTILINE)
    assert body, "the examples target has no commands"
    commands = body.group(1)
    for name in EXAMPLE_NAMES:
        line = [c for c in commands.splitlines() if f"docs/user/examples/{name}" in c]
        assert line, f"make examples doesn't build {name}"
        assert "strumbook" in line[0]
        assert "output/" in line[0]


# --- No old links -----------------------------------------------------------------


def searched_files() -> list[Path]:
    files = [
        *ROOT.glob("*.md"),
        ROOT / "Makefile",
        *ROOT.glob("docs/**/*.md"),
        *ROOT.glob(".github/**/*"),
        *ROOT.glob("src/**/*"),
        *ROOT.glob("tests/**/*"),
    ]
    skip = {Path(__file__).resolve()}
    return [
        p
        for p in files
        if p.is_file()
        and p not in skip
        and "__pycache__" not in p.parts
        and p.suffix not in {".pdf", ".pyc", ".png", ".jpg", ".ttf", ".otf"}
    ]


def lines_matching(pattern: re.Pattern[str]) -> list[str]:
    found = []
    for path in searched_files():
        try:
            lines = read_text(path).splitlines()
        except UnicodeDecodeError:
            continue
        found += [
            f"{path.relative_to(ROOT)}:{n}: {line.strip()[:90]}"
            for n, line in enumerate(lines, 1)
            if pattern.search(line)
        ]
    return found


def test_nothing_links_to_the_old_strumbook_files_page() -> None:
    # ADR-0003's own file name, 0003-strumbook-files.md, is fine.
    old = re.compile(r"(?<!0003-)strumbook-files\.md")
    assert lines_matching(old) == []


def test_nothing_points_at_the_old_books_folder() -> None:
    old = re.compile(r"books/christmas|\]\([^)]*\bbooks/")
    assert lines_matching(old) == []


def test_the_old_page_and_folder_are_gone() -> None:
    assert not (ROOT / "docs" / "strumbook-files.md").exists()
    assert not (ROOT / "books").exists()


# --- The README and developer guide ---------------------------------------------


def test_the_readme_links_the_user_guide_before_the_developer_guide() -> None:
    readme = read_text(ROOT / "README.md")
    user = readme.find("docs/user/README.md")
    assert user != -1, "the README doesn't link docs/user/README.md"
    dev = readme.find("docs/developer-guide.md")
    assert dev == -1 or user < dev


def test_how_work_happens_has_moved_to_the_developer_guide() -> None:
    readme = read_text(ROOT / "README.md")
    guide = read_text(ROOT / "docs" / "developer-guide.md")
    assert not re.search(r"^#+ How work happens", readme, re.MULTILINE | re.IGNORECASE)
    assert re.search(r"^#+ How work happens", guide, re.MULTILINE | re.IGNORECASE)
    assert re.search(r"^## Thanks$", readme, re.MULTILINE)


# --- Errors link to the new reference ---------------------------------------------


def test_a_toml_error_links_to_the_reference_page_that_exists(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "carols.strumbook.toml"
    path.write_text('[book\ntitle = "Carols"\n', encoding="utf-8")
    out = tmp_path / "book.pdf"
    code, err = run(path, out, capsys=capsys)
    assert_clean_error(code, err, out)
    link = "https://github.com/sam-tmts/strumbook/blob/main/docs/user/reference.md"
    assert link in err
    assert REFERENCE.is_file()


# --- The documented defaults match the code ---------------------------------------


def table_rows(section: str) -> dict[str, list[str]]:
    """The rows of a section's markdown tables: first cell, without backticks, to the
    other cells as written."""
    rows = {}
    for line in section.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows[cells[0].strip("`")] = cells[1:]
    return rows


def section_after(heading: str) -> str:
    text = read_text(REFERENCE)
    start = re.search(rf"^{re.escape(heading)}\s*$", text, re.MULTILINE)
    assert start, f"the reference has no heading {heading}"
    level = len(heading.split()[0])
    rest = text[start.end() :]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest


def bool_defaults() -> list[tuple[str, bool, bool]]:
    library, set_list = bookfile.TYPES["song-library"], bookfile.TYPES["set-list"]
    return [
        (key, value, set_list[key])
        for key, value in library.items()
        if isinstance(value, bool)
    ]


def test_the_settings_table_defaults_match_the_code() -> None:
    rows = table_rows(section_after("#### Settings"))
    wrong = []
    for key, library, set_list in bool_defaults():
        assert key in rows, f"the Settings table has no row for {key}"
        _, in_library, in_set_list = rows[key][:3]
        if key != "set-breaks" and in_library != f"`{str(library).lower()}`":
            wrong.append(f"{key} song library: {in_library}")
        if key != "set-breaks" and in_set_list != f"`{str(set_list).lower()}`":
            wrong.append(f"{key} set list: {in_set_list}")
    assert wrong == []


def test_the_options_table_defaults_match_the_code() -> None:
    rows = table_rows(section_after("## Options"))
    wrong = []
    for key, library, set_list in bool_defaults():
        if key == "set-breaks":
            continue
        option = f"--{key}"
        assert option in rows, f"the Options table has no row for {option}"
        _, in_library, in_set_list = rows[option][:3]
        on_off = {True: "`on`", False: "`off`"}
        if in_library != on_off[library]:
            wrong.append(f"{option} song library: {in_library}")
        if in_set_list != on_off[set_list]:
            wrong.append(f"{option} set list: {in_set_list}")
    assert wrong == []


# --- Every relative link and anchor in the docs resolves --------------------------

LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def outside_code(text: str) -> str:
    text = re.sub(r"^(```|~~~).*?^\1.*?$", "", text, flags=re.MULTILINE | re.DOTALL)
    return re.sub(r"`[^`\n]*`", "", text)


def slug(heading: str) -> str:
    heading = heading.strip().lower()
    return re.sub(r"[^\w \-]", "", heading).replace(" ", "-")


def anchors_of(path: Path) -> set[str]:
    text = re.sub(
        r"^(```|~~~).*?^\1.*?$",
        "",
        read_text(path),
        flags=re.MULTILINE | re.DOTALL,
    )
    return {slug(h) for h in re.findall(r"^#{1,6} +(.*?) *#*$", text, re.MULTILINE)}


def test_every_relative_link_and_anchor_in_the_docs_resolves() -> None:
    files = [ROOT / "README.md", *sorted(ROOT.glob("docs/**/*.md"))]
    broken = []
    for path in files:
        for target in LINK.findall(outside_code(read_text(path))):
            if re.match(r"(https?://|mailto:)", target):
                continue
            name, _, anchor = target.partition("#")
            where = (path.parent / name).resolve() if name else path
            shown = f"{path.relative_to(ROOT)}: {target}"
            if not where.exists():
                broken.append(f"{shown} (no such file)")
            elif anchor and (not where.is_file() or anchor not in anchors_of(where)):
                broken.append(f"{shown} (no such heading)")
    assert broken == []
