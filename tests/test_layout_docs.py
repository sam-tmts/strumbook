"""docs/layout.md names real layout values, with the values the code has."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "strumbook"
DOC = ROOT / "docs" / "layout.md"
HEADER = ["Name", "In", "Value", "What it does"]
MIN_ROWS = 10


def _cells(line: str) -> list[str]:
    """Split a table row on pipes that are not inside backticks."""
    cells, current, in_code = [], "", False
    for char in line.strip()[1:]:
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code:
            cells.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        cells.append(current.strip())
    return cells


def _rows() -> list[list[str]]:
    assert DOC.is_file(), "docs/layout.md does not exist"
    rows: list[list[str]] = []
    in_table = False
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            in_table = False
            continue
        cells = _cells(line)
        if cells == HEADER:
            in_table = True
        elif in_table and not re.fullmatch(r"[\s:|-]+", line):
            rows.append(cells)
    return rows


def _ticks(cell: str) -> list[str]:
    return re.findall(r"`([^`]+)`", cell)


def _definition(path: Path, name: str) -> str | None:
    """The right-hand side of the name's definition, or None if undefined.

    An empty string means a definition with nothing after an `=` on its first line.
    """
    text = path.read_text(encoding="utf-8")
    escaped = re.escape(name)
    if path.suffix == ".typ":
        match = re.search(
            rf"^#let {escaped}(?:\s*=\s*(.*)|\((.*))$", text, re.MULTILINE
        )
        comment = r"\s*//.*$"
    else:
        match = re.search(
            rf"^(?:{escaped}\s*=\s*(.*)|def {escaped}\((.*))$", text, re.MULTILINE
        )
        comment = r"\s+#.*$"
    if not match:
        return None
    line = match.group(1) if match.group(1) is not None else match.group(2)
    if match.group(1) is None and "=" in line:  # a function: take what follows its `=`
        line = line.split("=", 1)[1]
    elif match.group(1) is None:
        line = ""
    return re.sub(comment, "", line).strip()


def _has_token_run(fragment: str, actual: str) -> bool:
    """The fragment appears whole: not inside a longer number, word or name."""
    pattern = rf"(?<![\w.-]){re.escape(fragment)}(?![\w.-])"
    return re.search(pattern, actual) is not None


def _mm(path: Path, name: str) -> float:
    value = _definition(path, name) or ""
    match = re.fullmatch(r"([\d.]+)(mm|pt)", value)
    assert match, f"{name} in {path.name} is `{value}`, not a plain mm or pt length"
    return float(match[1]) * (25.4 / 72 if match[2] == "pt" else 1)


def test_layout_doc_index_rows_is_worked_out_from_the_code() -> None:
    book = SRC / "layout" / "book.typ"
    free = (
        297 - _mm(book, "index-top") - _mm(book, "bottom-m") - _mm(book, "index-head-h")
    )
    expected = str(int(free // _mm(book, "index-row-h")))
    rows = [row for row in _rows() if len(row) == 4 and row[0] == "`index-rows`"]
    assert rows, "docs/layout.md has no `index-rows` row"
    assert re.match(rf"{expected}(?![\w.])", rows[0][2]), (
        f"docs/layout.md says `index-rows` is {rows[0][2]!r}, "
        f"but the layout works out to {expected} rows per column"
    )


def test_layout_doc_has_tables_of_values() -> None:
    rows = _rows()
    assert len(rows) >= MIN_ROWS, (
        f"docs/layout.md has {len(rows)} value rows under "
        f"'| {' | '.join(HEADER)} |'; it needs at least {MIN_ROWS}"
    )


def test_layout_doc_rows_are_well_formed() -> None:
    problems = []
    for row in _rows():
        label = row[0] if row else "(empty row)"
        if len(row) != 4:
            problems.append(f"{label}: expected 4 cells, found {len(row)}")
        elif len(_ticks(row[0])) != 1 or row[0] != f"`{_ticks(row[0])[0]}`":
            problems.append(f"{label}: Name must be one backticked identifier")
        elif len(_ticks(row[1])) != 1 or row[1] != f"`{_ticks(row[1])[0]}`":
            problems.append(f"{label}: In must be one backticked path")
        elif not (SRC / _ticks(row[1])[0]).is_file():
            problems.append(
                f"{label}: src/strumbook/{_ticks(row[1])[0]} does not exist"
            )
    assert not problems, "docs/layout.md tables: " + "; ".join(problems)


def test_layout_doc_values_match_the_code() -> None:
    rows = [row for row in _rows() if len(row) == 4]
    assert rows, "docs/layout.md has no value rows to check"
    problems = []
    for name_cell, in_cell, value_cell, _ in rows:
        names, paths = _ticks(name_cell), _ticks(in_cell)
        if len(names) != 1 or len(paths) != 1 or not (SRC / paths[0]).is_file():
            continue  # reported by the well-formed test
        name, where = names[0], paths[0]
        actual = _definition(SRC / where, name)
        if actual is None:
            problems.append(
                f"docs/layout.md names `{name}` in {where}, but {where} does not define it"
            )
            continue
        for fragment in _ticks(value_cell):
            if not _has_token_run(fragment, actual):
                problems.append(
                    f"docs/layout.md says `{name}` is `{fragment}`, but {where} has `{actual}`"
                )
    assert not problems, "\n".join(problems)


def test_architecture_links_to_the_layout_doc() -> None:
    architecture = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
    assert "layout.md" in architecture, (
        "docs/architecture.md does not link to layout.md"
    )


def test_claude_md_says_to_update_the_layout_doc() -> None:
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "docs/layout.md" in claude, "CLAUDE.md does not mention docs/layout.md"
