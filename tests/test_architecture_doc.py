"""Issue #56: the architecture doc names its qualities, reads in short pieces and
matches the code.

These are the mechanical acceptance criteria. Whether the reasons are good and the
renderer section is clear is for review. The doc is read as text; nothing is built."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "architecture.md"
SRC = ROOT / "src" / "strumbook"

# "About six lines": a plain paragraph may run to six, a list item to seven.
MAX_PARAGRAPH = 6
MAX_ITEM = 7

ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s")
NAME = re.compile(r"`([\w./-]+\.(?:py|typ|json))`")
ISSUE_LINK = re.compile(r"https://github\.com/sam-tmts/strumbook/issues/\d+")
# Written at build time, so it is in no source folder.
GENERATED = {"fit.json"}
EXTRA = {"scripts/fit_report.py"}


def text():
    return DOC.read_text(encoding="utf-8")


def section(heading):
    """The body of a `## heading` section, up to the next `## `."""
    match = re.search(
        rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)",
        text(),
        re.MULTILINE | re.DOTALL,
    )
    assert match, f"no '## {heading}' heading in docs/architecture.md"
    return match.group(1)


def blocks(source):
    """(kind, lines) for each paragraph or list item outside code and tables."""
    found, current, kind, fenced = [], [], "paragraph", False

    def flush():
        nonlocal current, kind
        if current:
            found.append((kind, current))
        current, kind = [], "paragraph"

    for line in source.splitlines():
        if line.lstrip().startswith("```"):
            flush()
            fenced = not fenced
        elif (
            fenced
            or line.startswith("#")
            or line.lstrip().startswith("|")
            or not line.strip()
        ):
            flush()
        elif ITEM.match(line):
            flush()
            kind, current = "item", [line]
        else:
            current.append(line)
    flush()
    return found


def test_qualities_and_constraints_comes_before_building_a_book():
    headings = re.findall(r"^## (.+?)\s*$", text(), re.MULTILINE)
    assert "Qualities and constraints" in headings
    assert "Building a book" in headings
    assert headings.index("Qualities and constraints") < headings.index(
        "Building a book"
    )


def test_no_paragraph_runs_past_about_six_lines():
    too_long = [
        f"{len(lines)} lines: {lines[0].strip()[:60]}"
        for kind, lines in blocks(text())
        if len(lines) > (MAX_ITEM if kind == "item" else MAX_PARAGRAPH)
    ]
    assert not too_long, "too long:\n" + "\n".join(too_long)


def test_the_paragraph_finder_counts_items_and_skips_code_and_tables():
    sample = (
        "# Title\n\nOne\ntwo\n\n- item\n  goes on\n- next\n\n"
        "```\ncode\nmore\n```\n| a | b |\n| c | d |\n"
    )
    assert [(k, len(v)) for k, v in blocks(sample)] == [
        ("paragraph", 2),
        ("item", 2),
        ("item", 1),
    ]


def test_every_module_is_named():
    named = {
        name.rsplit("/", 1)[-1] for name in NAME.findall(text())
    }  # `layout/book.typ` counts as book.typ
    modules = [p.name for p in SRC.glob("*.py") if p.name != "__init__.py"]
    modules += [p.name for p in (SRC / "layout").glob("*.typ")]
    assert modules, "found no modules to check"
    missing = sorted(set(modules) - named)
    assert not missing, f"not named in backticks in docs/architecture.md: {missing}"


def test_every_file_the_doc_names_exists():
    real = {p.relative_to(SRC).as_posix() for p in SRC.rglob("*") if p.is_file()}
    names = {p.rsplit("/", 1)[-1] for p in real}
    gone = []
    for name in sorted(set(NAME.findall(text()))):
        if name in GENERATED or name in EXTRA:
            continue
        if name not in real and name not in names or "/" in name and name not in real:
            gone.append(name)
    assert not gone, f"named but not in src/strumbook/: {gone}"
    for name in EXTRA:
        assert (ROOT / name).is_file()


def test_planned_names_the_converter_and_links_issues():
    planned = section("Planned")
    assert "converter" in planned
    assert ISSUE_LINK.search(planned), "Planned should link open issues by URL"
    assert "importer" not in planned.lower()
