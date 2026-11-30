# StrumBook

**Songbooks that work wherever your group plays: from a church hall or a noisy pub.**

StrumBook turns a ukulele group's songs into a book made for a tablet. The songs are
plain text in ChordPro, with the chords in square brackets in the lyrics. Every song
starts on a new page and fits on one if it can. Tap a letter to find a song, or search
for a lyric. The chord shapes sit beside the words, for
standard or baritone ukulele. One StrumBook file describes the whole book, so it comes
out the same every time.

**Status: early days.** StrumBook builds a song library or a gig's set list, and it's
ready for groups to try. Expect it to change between versions.

## Read more

- **[User guide](docs/user/README.md):** what StrumBook makes, how to install it, and
  your first book. Then the [reference](docs/user/reference.md) and the
  [examples](docs/user/examples/).
- **For developers:** the [problem statement](docs/problem-statement.md),
  [architecture](docs/architecture.md), [developer guide](docs/developer-guide.md),
  [writing guide](docs/writing-guide.md) and [threat model](docs/threat-model.md).

## Licence

[MIT](LICENSE). The licence covers the software, not any songs it is used with. The
bundled Atkinson Hyperlegible font has its own licence, the
[SIL Open Font License](src/strumbook/layout/fonts/OFL.txt).

## Thanks

StrumBook builds on the great work of these projects:

| Project | What it does for StrumBook |
|---------|----------------------------|
| [Typst](https://typst.app) | Lays out every page of the book and writes the PDF: searchable text, links and bookmarks. |
| [typst-py](https://github.com/messense/typst-py) | Bundles the Typst compiler as a Python package, so installing StrumBook needs nothing else. |
| [Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/) | The Braille Institute's typeface, made so that letters are hard to mistake for each other. It keeps lyrics clear on a tablet at arm's length. |
| [Libertinus Serif](https://github.com/alerque/libertinus) | Bundled with Typst, it sets the sharp and flat signs (♯ ♭) on the Reference pages, which Atkinson Hyperlegible doesn't have. |
| [ChordPro](https://www.chordpro.org) | The song format: lyrics with chords inline, which StrumBook reads. |
| [Git](https://git-scm.com) | Downloads the song collections a StrumBook file names, if they're in Git, with the book maker's own sign-in. |
| [Christmas Songs](https://github.com/pathawks/Christmas-Songs) | Public-domain carols in ChordPro, used as test songs and in the examples. |
| [uv](https://docs.astral.sh/uv/) | Installs StrumBook, sets up the Python environment and pins every dependency. |
| [pytest](https://pytest.org) | Runs the tests. |
| [pypdf](https://github.com/py-pdf/pypdf) | Lets the tests and the fit report read the books they build: text, links and bookmarks. |
| [Ruff](https://docs.astral.sh/ruff/) | Checks and formats the code. |

The exact versions are pinned in [`uv.lock`](uv.lock).
