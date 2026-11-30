# Run from the repository root. The first failing command stops make.
.PHONY: check test format build examples fit-report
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

# The three books in docs/user/examples, from pathawks/Christmas-Songs, pinned. Each
# StrumBook file clones the carols into the user cache, so this needs the network:
# StrumBook only reads them and nothing is committed.
examples:
	uv run --locked strumbook docs/user/examples/christmas.strumbook.toml output/christmas.pdf
	uv run --locked strumbook docs/user/examples/christmas-baritone.strumbook.toml output/christmas-baritone.pdf
	uv run --locked strumbook docs/user/examples/carols-night.strumbook.toml output/carols-night.pdf

# Pages per song in a built book, to measure layout changes. A developer tool, not part
# of StrumBook; see docs/developer-guide.md.
fit-report:
	@test -n "$(BOOK)" || { echo "error: say which book: make fit-report BOOK=path/to/book.pdf" >&2; exit 2; }
	@uv run --locked python scripts/fit_report.py "$(BOOK)"
