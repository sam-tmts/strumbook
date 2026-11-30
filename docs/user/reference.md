# StrumBook reference

Every command, option and StrumBook file setting, with its values and defaults. New to
StrumBook? Start with the [user guide](README.md).

## The command

```sh
strumbook BOOK [OUTPUT.pdf] [options]
```

- `BOOK` is a StrumBook file (`.strumbook.toml`) or a folder of songs. A folder builds
  a song library of every `.cho` file in it.
- `OUTPUT.pdf` is where to write the book. It must end in `.pdf`, in any case.
  Default: the StrumBook file's or folder's name, ending `.pdf`, in the folder you're
  in: `carols.strumbook.toml` and a folder `carols` both give `carols.pdf`. An
  existing file of that name is replaced.
- Options may come before, between or after the two names.

StrumBook prints one line when it's done, such as
`Wrote carols.pdf: 28 songs, 0 warnings`. On a problem it prints `error: …`, writes no
book and exits with status 1 (2 for a mistake in the command itself). Warnings start
`warning: …`; the book is still built.

`strumbook --help` lists the options; `strumbook --version` prints the version.

## Options

Options override the StrumBook file's own settings: see
[Which setting wins](#which-setting-wins). On/off options take `on` or `off`. In a
StrumBook file the same settings are `true` or `false`: `--credits off` on the command
line is `credits = false` under `[book]`.

| Option | Values | Song library | Set list | What it does |
|---|---|---|---|---|
| `--title` | text | The StrumBook file's `title`, or the folder's name | The same | The book's title |
| `--edition` | text | "Last updated" and the build date | The same | The edition line on the title page, printed as given |
| `--type` | `song-library`, `set-list` | `song-library` | | The type of book. A set list needs a StrumBook file |
| `--title-page` | `on`, `off` | `on` | `on` | The title page |
| `--chords` | `on`, `off` | `on` | `off` | Chord shapes down the side of each song. With `off`, the lyrics take the whole width and the chord names in them stay |
| `--index` | `on`, `off` | `on` | `off` | The A-to-Z index |
| `--navigation` | `on`, `off` | `on` | `off` | The strip of links along the foot of each page |
| `--reference` | `on`, `off` | `on` | `off` | Reference: chord shapes and the notes in each chord |
| `--reference-notes` | `on`, `off` | `on` | `on` | The "Notes in each chord" page in Reference |
| `--reference-charts` | tunings, separated by commas, such as `GCEA,DGBE` | The book's `--tuning` | The same | A chord shapes page in Reference for each tuning, in order |
| `--credits` | `on`, `off` | `on` | `off` | Credits, each linked both ways with its song's credit line, then "About this book" |
| `--set-breaks` | `on`, `off` | | `on` with more than one set, or spares | A page before each set |
| `--mid-word-chords` | `inline`, `above` | `inline` | `inline` | Where a chord inside a word goes: see [Chords](#chords) |
| `--tuning` | `GCEA` or `ukulele`, `DGBE` or `baritone`, in any case | `GCEA` | `GCEA` | The tuning for chord shapes: see [Chords](#chords) |
| `--slash-chords` | `simplify`, `as-written` | `simplify` for GCEA, `as-written` for DGBE | The same | See [Chords](#chords) |
| `--pdf-tags` | `on`, `off` | `on` | `on` | Tags let screen readers read the book aloud. They roughly double the file size: about 30 MB for 500 songs. Turn them `off` if the book's too big to email |

## StrumBook files

A StrumBook file is TOML, named `<something>.strumbook.toml`. Text goes in quotes;
`"""` starts and ends text that runs over several lines. A `#` starts a comment.
The [examples](examples/) are complete files.

It has up to four tables: `[book]`, with the book's title and its settings;
`[sources.<name>]`, one per collection; `[songs]`; and `[[songs.set]]`, for set lists
only. A key StrumBook doesn't know gets a warning, not an error, so a file written
for a later version still builds.

### `[book]`

| Key | Value | Default |
|---|---|---|
| `title` | The book's title. Required | |
| `type` | `"song-library"` or `"set-list"` | `"song-library"` |
| `edition` | The edition line on the title page, printed as given, such as `"4th edition, January 2020"` | "Last updated" and the build date |
| `subtitle` | A line under the title on the title page | None |
| `image` | A PNG, JPEG or SVG picture for the title page, relative to the StrumBook file. It's scaled to fit | None |
| `notes` | Plain text for the title page, printed as typed. A blank line starts a new paragraph | None |
| `links` | Links along the foot of the title page: see below | None |

`links` is a list of `{ label = "…", url = "…" }`, printed in order:

| Key | Value |
|---|---|
| `label` | The text to tap. Required |
| `url` | An `http://` or `https://` address. Required |

```toml
links = [
  { label = "Where to get this book", url = "https://example.org/songbook.pdf" },
  { label = "Join our mailing list", url = "https://example.org/join" },
]
```

Only the label is printed. StrumBook never visits the addresses.

#### Settings

`[book]` also takes the book's settings: the same as the [options](#options), without
the `--`, and with `true` and `false` for on and off. The defaults depend on the type.

Put settings with `[book]`'s other keys, before the next table: in TOML, a key belongs
to the table above it. A setting written under `[songs]` gets a warning and is
ignored.

| Key | Value | Song library | Set list |
|---|---|---|---|
| `title-page` | `true`, `false` | `true` | `true` |
| `chords` | `true`, `false` | `true` | `false` |
| `index` | `true`, `false` | `true` | `false` |
| `navigation` | `true`, `false` | `true` | `false` |
| `reference` | `true`, `false` | `true` | `false` |
| `reference-notes` | `true`, `false` | `true` | `true` |
| `reference-charts` | A list of tunings, such as `["GCEA", "DGBE"]` | The book's `tuning` | The book's `tuning` |
| `credits` | `true`, `false` | `true` | `false` |
| `set-breaks` | `true`, `false` | | `true` with more than one set, or spares |
| `mid-word-chords` | `"inline"`, `"above"` | `"inline"` | `"inline"` |
| `tuning` | `"GCEA"` or `"ukulele"`, `"DGBE"` or `"baritone"`, in any case | `"GCEA"` | `"GCEA"` |
| `slash-chords` | `"simplify"`, `"as-written"` | `"simplify"` for GCEA, `"as-written"` for DGBE | The same |
| `pdf-tags` | `true`, `false` | `true` | `true` |

### `[sources.<name>]`

One table per collection. `<name>` is lower-case letters, digits and hyphens. Songs
refer to the collection by it, and Credits lists it: `[sources.carols]` is `carols`.

| Key | Value | Default |
|---|---|---|
| `path` | A folder on this computer, absolute or relative to the StrumBook file | |
| `git` | A Git repository's address: `https://…`, or ssh (`git@github.com:…`) | |
| `pin` | A commit or tag, for a `git` collection. A branch name stays where it was when first downloaded | The latest commit, fetched on every build |
| `folder` | Where the songs are inside the collection | `songs/` if there is one, otherwise the top level |
| `link` | A public web address for the collection, shown in Credits | "No public link" |

Each collection has `path` or `git`, not both. Two collections may share a `git`
address (with different `folder`s, say) only with the same `pin`.

StrumBook downloads `git` collections with your computer's `git`, so a private
repository works if you can already clone it. Keep passwords and tokens out of the
address: StrumBook refuses an address with sign-in details, and git asks for them
itself. A `git` address is never printed in a book.

### `[songs]`

A song is `"<collection>:<file name>"`: the collection's name, a colon, then the song's
file name without `.cho`, such as `"carols:Away In A Manger"`. The file name must match
exactly, capitals included.

| Key | Value | Type |
|---|---|---|
| `include` | `"all"` for every song in every collection, or a list of collection names, such as `["group", "band"]` | Song library |
| `pick` | A list of songs. In a set list, one unnamed set in the order listed | Both |
| `exclude` | A list of songs to leave out, even if `include` or `pick` brings them in. A song that doesn't exist gets a warning | Song library |
| `set` | The sets, written as `[[songs.set]]` tables: see below | Set list |
| `spares` | A list of songs after the last set, under "Spares and encores" | Set list |

A song library sorts its songs A to Z by title (or by `{sorttitle}`). If two
collections have a song with the same file name, the book has both, and the index shows
each one's artist.

### `[[songs.set]]`

A set list's sets, one table each, in running order:

| Key | Value |
|---|---|
| `name` | The set's name, such as `"Set 1"`. Required |
| `songs` | Its songs, in running order. Required |
| `running-time` | Free text, such as `"25 min"` |
| `notes` | Plain text for the set's break page |

A set list takes its songs from `[[songs.set]]` or `pick`, not both, then `spares`. A
song can be in only one set, or in spares. `include` and `exclude` are errors in a set
list; `[[songs.set]]` and `spares` are errors in a song library.

A set list has a title page, a running order (tap a song to go to it), then each set's
songs. With `set-breaks` on, each named set and the spares start with a break page:
name, running time and notes. Each song's title and page number link back to the
running order. With `navigation` on, the strip links the running order, each named set,
the spares and Reference, if it's on. A set list with only `pick` and no spares has no
strip.

## Which setting wins

Settings come in three layers, each overriding the one before:

1. **The type's defaults**, from `--type`, otherwise the StrumBook file's `type`,
   otherwise `song-library`.
2. **The StrumBook file's settings,** under `[book]`. These still apply when `--type`
   changes the type. A file with sets builds only as a set list, and one with
   `include` only as a song library.
3. **The command line's options.** `--title` and `--edition` override the StrumBook
   file's `title` and `edition` too.

## Chords

- **Tunings.** `GCEA` is a standard ukulele and `DGBE` a baritone. `--tuning` sets the
  chord shapes beside each song and, unless `--reference-charts` says otherwise, in
  Reference. The chord names in the lyrics stay the same. With chord shapes on, the
  title page names the tuning, and any other tuning Reference has a chart for.
- **Slash chords.** `simplify` drops a slash chord's bass note when it's already in the
  chord: `Am/C` prints as `Am`, but `C/B` stays. It's the default for GCEA, which has no
  real bass string. The song files never change.
- **Chords inside a word.** A chord inside a word, such as `a[D]wakes`, is drawn inline
  by default, which splits the word for search. `above` floats it over the join, so
  search finds the whole word.
- **Chords StrumBook can't draw.** A chord with no shape keeps its name in the lyrics
  and gets a warning when chord shapes are on.
- **Capo.** Chords are played as written: `{capo}` is ignored.

## Fitting songs on a page

StrumBook fits each song on one page if it can, changing as little as it must: first
closer lines, then smaller text (never below 11.5pt), then repeated choruses printed
as just their label. Only then does a song drop its chord shapes, which it also drops
if it has more than 12 and needs more than one page anyway. The chord names in the
lyrics always stay.

## ChordPro

StrumBook reads each song's title, artist, subtitle, sort title (`{sorttitle}`),
credits (`{words}`, `{music}`, `{translation}` and their usual variants), verses,
choruses and chords. It ignores metadata a book doesn't show, such as `{key}`, `{capo}`
and `{copyright}`. Any other directive gets a warning and is left out.

## Errors and warnings

Anything StrumBook can't use is an error: a value it doesn't accept, a song or folder
that isn't there, a collection with no songs or one it can't download, an `image`
that isn't a PNG, JPEG or SVG, or a `folder` outside its collection. An error writes
no book. A key StrumBook doesn't know, a ChordPro directive it doesn't know, a chord
with no shape and an `exclude` that finds nothing are warnings.

An error or warning about a StrumBook file's settings starts with its file name, and
usually the table: `carols.strumbook.toml: [songs] pick: …`.

If the file isn't valid TOML, the error gives the line and, for the usual slips, how
to write it. `{title: Carols}`, `title: Carols` and `title = Carols` all become
`title = "Carols"`, and `credits = off` becomes `credits = false`.

## Downloaded collections

StrumBook keeps the collections it downloads in your computer's cache folder:

| System | Folder |
|---|---|
| macOS | `~/Library/Caches/strumbook/` |
| Windows | `%LOCALAPPDATA%\strumbook\cache\` |
| Linux | `$XDG_CACHE_HOME/strumbook/`, usually `~/.cache/strumbook/` |

Deleting it is always safe: the next build downloads them again. The first download
needs a network. After that, a pinned collection builds offline. An unpinned one
fetches the latest on every build; without a network, it uses the copy from last time
and warns that it may be out of date. Only `git` collections need `git`.
