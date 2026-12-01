# StrumBook

**Songbooks that work wherever your group plays: from a church hall or a noisy pub.**

Every ukulele group needs a common songbook. It has to be easy to read on a tablet,
work for beginners and old hands on any size of ukulele, and be easy to add new songs
to. One big PDF, stitched together over the years, doesn't do any of these well.

StrumBook builds that songbook for you, as a PDF made for reading on a tablet:

- **Easy to read.** A clean layout in a typeface designed to be clear at arm's length.
  Every song starts on a new page and fits on one if it can.
- **Quick to get around.** One tap from any page takes you to the index and back, and
  the A–Z letters take you straight to the songs under each letter.
- **Your chord shapes.** Chord diagrams beside each song, for standard or baritone
  ukulele.
- **Search that works.** Search for a line of a song and you'll find it, with no chord
  names getting in the way.
- **Credit where it's due.** Who wrote each song, gathered at the back of the book and
  linked to the song itself.

## How it works

Every song is a plain-text [ChordPro](https://www.chordpro.org) file, with the chords
in square brackets right where you play them. A folder of songs is a **collection**.
A short StrumBook file says which songs go in a book, so one collection can make lots
of books: the group's A–Z songbook, a band's repertoire, or Friday's set list in
running order.

Got your songs as PDFs? A companion tool to convert them is on the way.

**Status: early days.** StrumBook already builds complete books, and groups can start
trying it now. Expect a few rough edges, and expect things to change between versions.
Let us know how you get on [on GitHub](https://github.com/sam-tmts/strumbook/issues).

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
