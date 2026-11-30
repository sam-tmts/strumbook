# Developer guide

The tools, commands and conventions for working on StrumBook. For how the code is
structured, see [architecture](architecture.md); for how StrumBook's messages, help
and books should sound, see the [writing guide](writing-guide.md). The
[user guide](user/README.md) is for book makers. Its address is printed as a QR code,
so never move or rename `docs/user/README.md`.

## How work happens

Each change starts as a GitHub issue (Build, Bug or Spike) and arrives as a pull
request. [CLAUDE.md](../CLAUDE.md) is the working agreement; the
[architecture](architecture.md), this guide and the [threat model](threat-model.md)
cover the rest.

Song collections live in their own repositories, which can be private. This repository
holds only the tool and public-domain test songs.

## Tools

Python 3.12, [uv](https://docs.astral.sh/uv/) for environments and the lockfile,
pytest, and Ruff for lint and formatting ([ADR-0001](adr/0001-python-toolchain.md)).
Run commands from the repository root:

```sh
uv sync --locked      # set up .venv from uv.lock
make check            # pytest, ruff check, ruff format --check: the same as CI
make format           # format the code
make build            # build the package into dist/
```

`--locked` makes a command fail rather than quietly change `uv.lock`. To change
dependencies, edit `pyproject.toml`, run `uv lock`, and commit both files.

## Tests

Name tests for the behaviour they check (`test_unknown_arguments_fail`). Use temporary
directories and public-domain or synthetic songs. `tests/conftest.py` blocks network
access; a test that needs songs uses the carols in `tests/fixtures/carols/` or writes
synthetic ones. Tests read built PDFs with pypdf (text, links, bookmarks), through
`tests/pdf_helpers.py`.

## Sample books

CI builds a sample book from the fixture carols on every run that passes its checks,
and uploads it as a PDF, kept for 30 days. Its title and file name give the PR number
and head commit, so samples can be told apart on a tablet; on a PR, it's built from
the PR merged into its base. To find it, open **Details** for `checks` on the PR, then
the run's **Summary**: the sample is linked there and listed under Artifacts.
Downloading needs a GitHub sign-in.

CI builds only `tests/fixtures/`. Anyone signed in to GitHub can download the sample,
so never point it at private songs. To build one locally, into `output/` (which git
ignores):

```sh
uv run --locked strumbook tests/fixtures/carols output/carols.pdf
```

`make examples` builds the three books in [`user/examples/`](user/examples/) from all
28 carols in [pathawks/Christmas-Songs](https://github.com/pathawks/Christmas-Songs),
pinned to a commit: `output/christmas.pdf`, `output/christmas-baritone.pdf` and
`output/carols-night.pdf`. StrumBook clones the carols into the user cache folder
(the [reference](user/reference.md#downloaded-collections) says where; deleting it is
always safe), and each build prints the number of warnings, which should be 0. Sam
shares these PDFs from Google Drive as the example books. It needs network access to github.com the first
time, so CI doesn't run it. A Claude Code sandbox can't write to the cache folder: run
it in your own terminal.

### Fit report

`make fit-report BOOK=output/carols.pdf` counts the pages a built book gives each song:
total pages, index pages, songs on one, two and three or more pages, and each song
over one page. Then it counts the songs at each step of the
[fit](layout.md#fitting-a-song-on-one-page) and names those past step 0, from the
book's `fit.json` attachment (a book built before the fit says `Fit: not recorded`).
Use it to measure a layout change before and after, and quote the
numbers in the PR. Songs are the bookmarks the Index or Running order links to (with
the index off, every song's bookmark), so set breaks, Reference and Credits don't count. The script is `scripts/fit_report.py`,
outside the package. Run it on a private book only on your own machine: a PR may quote
that book's totals, never its song names.

The fixture carols include long songs and a repeated chorus for this: see
[their README](../tests/fixtures/carols/README.md).

Tests never touch the network or the real cache: the `isolated_home` fixture points the
cache at a temporary folder, and a local bare repository stands in for GitHub, through
git's `insteadOf` setting in the environment.

The layout lives in `src/strumbook/layout/book.typ`; the chord shapes in one table per
tuning, `src/strumbook/chords-<tuning>.json` (frets per string, in the tuning's order:
G C E A, or D G B E). A new tuning needs a table with the same chords, and a line in
each of `TUNINGS`, `TUNING_NAMES` and `SLASH_DEFAULTS` in `chords.py`. The notes in
each chord, for the Reference pages, are fixed data in `src/strumbook/chord-notes.json`.
The chord tables and the notes were checked by Sam: change them only through a Bug
issue.

## Working with song collections

Collections live in their own repositories. For work that needs one, add its folder to
the Claude Code session (**+ > Add folder** in the desktop app), and write generated
books outside this repository. Treat collections as read-only unless the task says
otherwise.

## Templates

| For | Where |
|-----|-------|
| Build, Bug and Spike issues | `.github/ISSUE_TEMPLATE/` (GitHub only reads them there) |
| Pull requests | `.github/PULL_REQUEST_TEMPLATE.md` |
| ADRs | [`templates/adr.md`](templates/adr.md), copied to `adr/NNNN-short-title.md` |
| Release notes | [`templates/release-notes.md`](templates/release-notes.md) |

## Releases

Versions follow [semver](https://semver.org) and live only in `pyproject.toml`. To
release: choose the version from the semver impact of the PRs merged since the last
release; set it in `pyproject.toml` through a PR; once merged, tag `vX.Y.Z` on `main`
and publish a GitHub release with notes from the template. The GitHub releases are the
changelog.
