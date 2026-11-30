# Architecture

How StrumBook is built. Diagrams are Mermaid, so GitHub renders them. Update this in
the same PR as any change to the structure. What each page looks like, and why, is in
[How a book is laid out](layout.md).

## Context

```mermaid
flowchart LR
    maker([Book maker]) -- runs --> sb[StrumBook CLI]
    coll[(Song collections<br>ChordPro files in git)] -- read --> sb
    sb -- writes --> pdf[/Songbook PDF/]
    pdf -- read on a tablet --> players([Players])
```

StrumBook runs on the book maker's own computer. It reads songs from one or more
collections and writes one PDF book per run.

## Qualities and constraints

- **Works offline.** The only network use is the system's `git` fetching a StrumBook
  file's `git` collections. Once downloaded, a pinned collection builds offline; an
  unpinned one falls back to its cached copy, with a warning. Tests block the network
  ([developer guide](developer-guide.md#tests)).
- **Books look the same everywhere.** The fonts are bundled in `layout/fonts/` and
  system fonts are ignored, so a book doesn't depend on the computer that built it
  ([ADR-0002](adr/0002-chordpro-format-typst-renderer.md)).
- **Windows, macOS and Linux.** Pure Python plus Typst's prebuilt compiler. Windows
  on ARM waits for a Typst package for it, and
  [#73](https://github.com/sam-tmts/strumbook/issues/73) checks Windows itself.
- **One runtime dependency,** `typst`, pinned exactly because it's pre-1.0
  ([threat model](threat-model.md)).
- **Songs are untrusted input.** They reach Typst only as JSON data, never as markup,
  and Typst reads nothing outside `layout/`. Collections are only read, never
  changed ([threat model](threat-model.md)).
- **No private songs in this repository.** Tests and the CI sample use only the
  public-domain fixture carols ([threat model](threat-model.md), CLAUDE.md's Data rule).
- **The same book every time.** A StrumBook file holds everything needed to rebuild a
  book; a `pin` fixes a `git` collection's songs
  ([ADR-0003](adr/0003-strumbook-files.md)).
- **One line per problem.** Errors and warnings say what happened, where and what to
  do next, with no traceback ([writing guide](writing-guide.md)).

## Building a book

`strumbook BOOK [OUTPUT.pdf]` builds the book a
[StrumBook file](user/reference.md#strumbook-files) describes; a folder as `BOOK` is
the shortcut for every song in it. Either way it writes one PDF:

```mermaid
flowchart LR
    toml[StrumBook file] --> bookfile[StrumBook files<br>bookfile.py]
    bookfile -- git collections --> sources[Sources<br>sources.py]
    sources -- git clone/fetch --> cache[(User cache)]
    bookfile -- chosen .cho files --> reader
    cho[ChordPro files] --> reader[Reader<br>chordpro.py]
    reader --> model[Book model<br>book.py, chords.py]
    model --> renderer[Page renderer<br>render.py + layout/]
    renderer -- Typst --> pdf[/PDF/]
```

### Modules

Everything is in `src/strumbook/`.

- **CLI** (`cli.py`): one argparse parser, no subcommands; `__main__.py` lets
  `python -m strumbook` run it. It layers the settings: the type's defaults, the
  StrumBook file's `[book]`, then command-line options. With `chords` off, it leaves
  out the "no chord shape" warnings.
- **Output** (also `cli.py`): by default in the current folder, not beside the
  StrumBook file, which may be in a collection's repository. An output must end in
  `.pdf`, so a slip can't overwrite a StrumBook file.
- **StrumBook files** (`bookfile.py`): reads a StrumBook file with `tomllib`, checks
  it, resolves each collection to a folder and chooses the songs. It returns the book
  with the settings under its `[book]`, and holds each type's defaults (`TYPES`). Its
  errors and warnings start with the file's name, added in one place.
- **Sources** (`sources.py`): clones a `git` collection into the user cache with the
  system's `git`, then fetches the latest or checks out the `pin`. Only `https` and
  ssh addresses reach `git`, always after `--`.
- **Reader** (`chordpro.py`): the ChordPro subset we use: title, sort title, artist,
  subtitle, credits, verses, choruses and inline chords. Metadata a book doesn't show
  is ignored; other directives are skipped with a warning.
- **Book model** (`book.py`): the songs in order (A to Z, or a set list's running
  order, with its sets and spares as `Section`s). It groups each song's chords into
  diagrams, one per fingering; finds choruses that repeat an earlier one exactly; and
  chooses each song's fit step from measured page counts (`choose_fit`,
  [ADR-0004](adr/0004-fitting-songs-on-one-page.md)). It knows nothing about pages.
- **Chords** (`chords.py`): the chord shapes, one table per tuning
  (`chords-gcea.json`, `chords-dgbe.json`); simplifying slash chords; and the notes in
  each chord (`chord-notes.json`), which are fixed data checked by Sam.
- **Page renderer** (`render.py`): the only code that knows about Typst. See below.
- **Layout** (`layout/book.typ`, `layout/chord-names.typ`): the Typst that draws
  every page, from JSON data. The bundled Atkinson Hyperlegible has no sharp or flat
  signs, so ♯ and ♭ come from Libertinus Serif, which Typst bundles.

Outside the package, `scripts/fit_report.py` counts the pages a built book gives each
song ([developer guide](developer-guide.md#fit-report)).

### The page renderer

`render.py` turns the book model into data for `layout/book.typ` and compiles it in
three offline passes:

1. **Outline the chord names** to SVG with `layout/chord-names.typ`, so they stay out
   of the searchable text. Each is printed as `slash-chords` says.
2. **Measure each song** at every step of the fit, with and without its diagram
   column, and choose its step
   ([Fitting a song on one page](layout.md#fitting-a-song-on-one-page)).
3. **Compile the book:** the title page, the index or running order, the songs,
   Reference and Credits, each part as the settings say.

It also works out the link strip's cells (letters, or a set list's sets), and
attaches each song's fit step to the PDF, for the fit report. The notes in each chord
are the only chord names in the searchable text. Besides the songs, the renderer reads
one file: the title page's image, whose bytes it passes to Typst.

## Planned

- **A converter,** a separate tool outside StrumBook (decided on 26 November 2026). It
  drafts ChordPro from PDFs or chords-over-lyrics text, writes it into a collection
  for a person to check, and never runs during a build.
- **The next release,** [0.2.0](https://github.com/sam-tmts/strumbook/milestone/2):
  for example, performance notes
  ([#36](https://github.com/sam-tmts/strumbook/issues/36)), chorus recall
  ([#37](https://github.com/sam-tmts/strumbook/issues/37)) and two columns for short
  songs ([#51](https://github.com/sam-tmts/strumbook/issues/51)).
- **The RHS layout** is also planned for 0.2.0, but has no issue yet.

Add modules when an issue needs them, not before.
