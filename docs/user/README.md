# StrumBook user guide

**Songbooks that work wherever your group plays: from a church hall or a noisy pub.**
StrumBook turns your group's songs into a book made for a tablet. Tap a letter to find
a song. Search for a lyric and actually find it. The chord shapes sit right beside the
words.

This guide is for whoever puts the book together. You'll need to be happy typing a
command or two; you won't need to know anything about programming. For every option
and setting, see the [reference](reference.md).

## What StrumBook makes

A **book**: one PDF, laid out for a tablet held at arm's length. Each song starts on a
new page, and StrumBook works hard to fit it on one, so nobody turns a page mid-verse.
A song library has:

- a **title page**, with your title, the date and how many songs;
- an **index**, A to Z, where every row is a link;
- the **songs**, each with its chord shapes down the side;
- a strip of links along the foot of every page, to the index, each letter and
  Reference;
- **Reference** at the back: every chord's shape, and the notes in each chord;
- **Credits**: who wrote each song, and how the book was made.

There are two types of book:

- A **song library** holds everything, A to Z: the group's whole repertoire.
- A **set list** is for a gig: the songs in the order you'll play them, perhaps in
  sets, with spares at the back. It leaves out the index, chord shapes, the strip of
  links, Reference and Credits unless you ask for them, so there's less to scroll
  past on the night.

## Songs and collections

StrumBook reads songs written in **ChordPro**: a plain-text format for songs, with the
chords written in square brackets inside the lyrics. Each song is one file ending in
`.cho`. A folder of songs is a **collection**. It can be a folder on your computer, or
a Git repository: Git is a way of keeping files in sync and tracking changes, and
GitHub is a website that hosts them.

StrumBook never changes your songs. It only reads them.

## StrumBook files

A **StrumBook file** says which songs go in a book and how to build it. It's written
in TOML, the simple `key = "value"` format, and its name ends in `.strumbook.toml`.

Here's a ChordPro song and a StrumBook file side by side. A ChordPro file is the sheet
music; a StrumBook file is the running sheet.

`songs/Kettle's On.cho`, a song:

```text
{title: Kettle's On}
{artist: The Thursday Strummers}

[C]Kettle's on and the [F]chairs are out,
[G]tune your strings and [C]give a shout.

{start_of_chorus}
[F]Strum it [C]loud, [G]strum it [C]proud,
[F]Thursday [C]night with the [G]Thursday [C]crowd.
{end_of_chorus}
```

`thursday.strumbook.toml`, a book:

```toml
[book]
title = "Thursday Night Songbook"

[sources.group]
path = "songs"

[songs]
include = "all"
```

| | ChordPro song | StrumBook file |
|---|---|---|
| Holds | One song: words, chords, title, credits | No songs: only which ones, and how to lay out the book |
| Ends in | `.cho` | `.strumbook.toml` |
| Lives | In a collection | Anywhere: beside your songs, in its own folder, wherever suits |
| Written in | ChordPro | TOML |

A StrumBook file can draw on several collections at once. It can take all of one
and a few songs from another, or set the book up as a set list. A band's book might
take its own songs and pick a few of the group's:

```toml
[songs]
include = ["band"]                       # every song in the band's collection
pick = ["group:Kettle's On"]             # one song from the group's
exclude = ["band:Work In Progress"]      # and one left out
```

The examples use a public collection of Christmas carols:

- [`christmas.strumbook.toml`](examples/christmas.strumbook.toml): every carol, A to Z.
- [`christmas-baritone.strumbook.toml`](examples/christmas-baritone.strumbook.toml):
  the same book for baritone ukulele.
- [`carols-night.strumbook.toml`](examples/carols-night.strumbook.toml): a carol
  night's set list, in two sets with spares.

## Install StrumBook

You'll install two things: **Git**, which fetches StrumBook from GitHub and later
downloads collections, and **uv**, which installs StrumBook and the Python it runs on.
Then one command installs StrumBook itself. You need Git even if your songs are all on
your computer.

### On macOS

Open **Terminal** (it's in Applications, then Utilities).

1. Install Git, as part of Apple's command-line tools. If it says they're already
   installed, you have Git:

   ```sh
   xcode-select --install
   ```

2. Install uv:

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. Close Terminal and open it again, then install StrumBook:

   ```sh
   uv tool install --python 3.12 git+https://github.com/sam-tmts/strumbook@v0.1.0
   ```

### On Windows

Open **PowerShell** from the Start menu.

1. Install Git. If it says Git is already installed, you're set:

   ```powershell
   winget install --id Git.Git -e --source winget
   ```

2. Install uv:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

3. Close PowerShell and open it again, then install StrumBook:

   ```powershell
   uv tool install --python 3.12 git+https://github.com/sam-tmts/strumbook@v0.1.0
   ```

Windows on ARM (such as a Surface Pro X) isn't supported yet: the part of StrumBook
that lays out pages has no version for it. Linux works as the Mac does, with Git from
your package manager.

### Check it worked

```sh
strumbook --version
```

You'll see `strumbook 0.1.0`. If your computer says it can't find `strumbook`, run
`uv tool update-shell`, then close the window and open it again.

To move to a later version, run the install command again with its number in place of
`v0.1.0`.

## Your first book

1. **Make a folder** for your book, and open Terminal or PowerShell in it.

2. **Write a StrumBook file.** Save this as `carols.strumbook.toml` in your folder. It
   uses a public collection of Christmas carols on GitHub:

   ```toml
   [book]
   title = "Carols"

   [sources.carols]
   git = "https://github.com/pathawks/Christmas-Songs"
   pin = "263d5ce"   # this version of the carols, so you see what we see
   link = "https://github.com/pathawks/Christmas-Songs"

   [songs]
   include = "all"
   ```

3. **Build it:**

   ```sh
   strumbook carols.strumbook.toml
   ```

   StrumBook downloads the carols, then tells you what it made:

   ```text
   Wrote carols.pdf: 28 songs, 0 warnings
   ```

4. **Open `carols.pdf` on your tablet.** Tap a song in the index, then its title to
   come back. Search for "shepherds" and see where it takes you.

Now point it at your own songs. Replace the whole `[sources.carols]` table, `pin`
and all, with a folder on your computer:

```toml
[sources.group]
path = "my-songs"
```

The folder is relative to the StrumBook file. Build again, and it's your book.

No StrumBook file yet? Give StrumBook a folder instead, and it builds every song in
it:

```sh
strumbook my-songs
```

## When something goes wrong

StrumBook stops, writes no book, and says what happened, where, and what to do next:

```text
error: carols.strumbook.toml: [songs] pick: there's no silent night.cho in [sources.carols] (did you mean "Silent Night"?)
```

Warnings are gentler: the book still gets built. StrumBook warns about ChordPro it
doesn't know, and chords it has no shape for, so you can fix the song if you like.

## Where to look next

- The [reference](reference.md): every option, every setting in a StrumBook file, and
  their defaults.
- The [examples](examples/): three StrumBook files to copy from.
