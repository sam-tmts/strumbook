# Run from the repository root. The first failing command stops make.
.PHONY: check test format build christmas fit-report
check:
	uv run --locked pytest
	uv run --locked ruff check .
	uv run --locked ruff format --check .

test:
	uv run --locked pytest

format:
	uv run --locked ruff format .

build:
	uv build --no-sources

# The whole of pathawks/Christmas-Songs, pinned, as a full book. The StrumBook file clones
# it into the user cache: StrumBook only reads it and nothing is committed.
christmas:
	uv run --locked strumbook build books/christmas.strumbook.toml -o output/christmas-carols.pdf

# Pages per song in a built book, to measure layout changes. A developer tool, not part
# of StrumBook; see docs/developer-guide.md.
fit-report:
	@test -n "$(BOOK)" || { echo "error: say which book: make fit-report BOOK=path/to/book.pdf" >&2; exit 2; }
	@uv run --locked python scripts/fit_report.py "$(BOOK)"
