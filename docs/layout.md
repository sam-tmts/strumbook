# How a book is laid out

What each kind of page looks like, the rules it follows (above all, what happens when
something doesn't fit), and the values in the code that control it. Read this before
changing how a page looks. [Architecture](architecture.md) covers how the code is
organised; this covers what it draws.

All pages are drawn by `src/strumbook/layout/book.typ` from data that `render.py`
prepares; a few rules live in `src/strumbook/book.py`. The values below are named as
they are in the code, which is where to change them. A test checks that this
document's tables still match the code.

Not covered yet: the Reference, Credits, About and set-list pages.

## Every page

```
┌────────────────────────────────────────────────┐
│                                            12  │ ← page number, 15pt bold red, 13mm down
│                                                │
│   …the page's own content…                     │
│                                                │
│ ≡   A  B  C  D  E  F  G  …  X  Y  Z   ▦        │ ← link strip, 5–16mm above the foot
└────────────────────────────────────────────────┘
  ↑ side margin, 16mm, both sides
```

- **A4 portrait,** with a 16mm margin each side.
- **Type:** Atkinson Hyperlegible, chosen for legibility. [Architecture](architecture.md)
  says where the fonts come from.
- **Colours:** near-black for text; grey for what's secondary (artists, credits,
  labels); red for page numbers, chord names and index letters; pale grey for rules.
  Chord names take their red from `layout/chord-names.typ`, which repeats the value.
- **Chord names are pictures, not text:** each is outlined, so searching a book finds
  lyrics without chord names getting in the way
  ([ADR 0002](adr/0002-chordpro-format-typst-renderer.md)).
- **The page number,** top right. On a song page it links to the song's row in the
  index, or in a set list to the running order; on a set's break page, to the running
  order. Elsewhere it isn't a link. The title page has none.
- **The link strip** runs along the foot of every page after the title page: the
  index icon, the letters A to Z (a set list has its set names instead) and the
  Reference icon ([#4]). Each cell is the same width. The current one is bold, with a
  red bar under it. A letter with no songs is pale and jumps to the next letter that
  has some. `--navigation off` removes it; set lists leave it off unless asked.

| Name | In | Value | What it does |
|---|---|---|---|
| `side` | `layout/book.typ` | `16mm` | The margin each side of every page. |
| `bottom-m` | `layout/book.typ` | `26mm` | Where the body of a page stops, above the strip. Song pages run 10pt lower. |
| `strip-h` | `layout/book.typ` | `11mm` | The link strip's height. Tools that find strip links rely on its position: see `scripts/fit_report.py`. |
| `red` | `layout/book.typ` | `#b3261e` | Page numbers, index letters and the strip's current-page bar. |
| `muted` | `layout/book.typ` | `#6b7280` | Artists, credits, chorus labels and index page numbers. |

## Title page

The first page, with no page number and no link strip. Everything is centred.

```
┌────────────────────────────────────────────────┐
│                                                │
│                The Cambridge                   │ ← title, 36pt bold, balanced
│              Ukulele Songbook                  │   over as few lines as it needs
│               Christmas 2026                   │ ← subtitle, 18pt
│                                                │
│        ┌──────────────────────────────┐        │
│        │                              │        │ ← image, scaled to fit: up to
│        │          the image           │        │   the full width and 42% of the
│        │                              │        │   page's height
│        └──────────────────────────────┘        │
│                                                │
│   Last updated 30 November 2026 · 134 songs    │ ← edition line, 14pt grey
│     Chord shapes: standard ukulele (GCEA)      │ ← tuning line, 10pt grey
│                                                │
│       Bring mince pies. Carols marked …        │ ← notes, 12pt
│                                                │
│     Get this book    Join our mailing list     │ ← links, along the foot
└────────────────────────────────────────────────┘
```

- **The title,** 36pt bold, is kept to `title-page-w`, narrower than the page. A
  title that needs more than one line is set at the narrowest width that still fits
  it on that many lines, so "The Cambridge Ukulele Songbook" breaks into two lines of
  about the same length, and "Christmas Carols" stays on one ([#28]).
- **The subtitle,** if any, 18pt, under the title.
- **The image,** if any (`image` in the StrumBook file): a PNG, JPEG or SVG, scaled to
  fit the text width and `image-h` of height, keeping its shape. Square corners, no
  frame.
- **The edition line,** 14pt grey: "Last updated 30 November 2026" when the book has
  no edition of its own, or the edition as given ("4th edition, January 2020"), then
  the song count.
- **The tuning line,** 10pt grey, just under it: the song diagrams' tuning, and any
  other tuning the Reference has a chart for ("Chord shapes: standard ukulele (GCEA),
  with baritone (DGBE) in Reference"). A book without diagrams has none.
- **The notes,** 12pt, as typed, line breaks and all.
- **The links** (`links` in the StrumBook file), each label tappable to its address,
  red, in a row along the foot of the page, wrapping onto a second row if needed.
- The space above the title is half that between the notes and the links, so a plain
  book sits in the upper part of the page, and a full one fills it.
- `--title-page off` leaves it out.

| Name | In | Value | What it does |
|---|---|---|---|
| `title-page-w` | `layout/book.typ` | `150mm` | The widest the title gets before it breaks onto another line. |
| `image-h` | `layout/book.typ` | `0.42 * 297mm` | The tallest the image gets, as a share of the page's height. |

## Song page

Margins, page number and strip are as on [every page](#every-page).

```
┌────────────────────────────────────────────────────────┐
│ Ding Dong Merrily On High                          4   │ ← title line, in the header
│ Words: George Ratcliffe Woodward, 1924 · Music: …      │ ← credit line, 9pt grey
│                                          │   GCEA      │ ← the book's tuning
│ G Ding dong! merrily on D high           │    G        │
│ In G heav'n the bells are C ringing:     │   ┌┬┬┐      │ ← diagram column:
│ …                                        │   ├┼┼┤      │   one diagram per shape,
│                                          │    D        │   8.5mm wide
│ ▌ Chorus                                 │   ┌┬┬┐      │
│ ▌ G Glo-D o-G o-C o-G o-D oria,          │   ├┼┼┤      │
│ ▌ G Hosanna in D excel-G sis!            │             │
│                                          │             │
│ G E'en so here below, be D low…          │             │
│                                          │             │
│ ▌ Chorus                                 │             │ ← a repeated chorus, collapsed
│                                                        │   (at the fit's late steps)
│ Continues on page 5 →                                  │ ← only when the song runs on
│ ≡   A  B  C  D  …  Z   ▦                               │
└────────────────────────────────────────────────────────┘
```

### The title line

- **The title, 22pt bold, then the artist, 11pt grey, on one line** ([#46]). It sits in
  the page's header, which has room for one line only.
- **If the title and artist don't both fit at 22pt, the artist moves down** to start
  the credit line, and the title stays at 22pt ([#61]): fewer sizes on the page, and a
  simpler rule. Only a title too long for the line by itself (about 40
  characters or more) shrinks, just enough to fit. It never wraps.
- **On a continuation page,** "(continued)" takes the artist's place at half the
  title's size, and the pair shrinks together only if it must.
- **The title links** to the song's row in the index, or in a set list to the running
  order ([#4]). Each song is also a bookmark.

### The credit line

- **Under the title line,** 9pt grey: the subtitle, then the words, music and
  translation credits ("Words: … · Music: …"), led by the artist if it moved down. The
  credits link to the song's entry on the Credits page.
- Lyrics start a little lower on a song with a credit line; it's tucked up under the
  title line to keep the gap small.

### Lyrics and sections

- **Lyrics are 13pt,** or a little smaller where a song needs it to
  [fit on one page](#fitting-a-song-on-one-page). A line too long for the width wraps, with the rest indented.
- **Chord names sit in the line, in red, before the syllable they're played on,**
  their tops level with the lyric's capitals. A chord inside a word ("a[D]wakes")
  sits in the line too, which splits the word for search; with
  `--mid-word-chords above` it floats above the join instead, so the word stays whole,
  and lines are further apart to make room.
- **Sections** (verses, choruses) have a little more space between them than lines.
- **A section of 16 lines or fewer never splits across pages** ([#4]), so a verse or
  chorus is never interrupted by a page turn. If it doesn't fit, it moves whole to the
  next page, which can leave a gap at the foot ([#50] will tidy this). A longer
  section may split.

### Choruses

- **A chorus has a grey italic "Chorus" label above it and a grey rule down its left.**
  A blank line inside a chorus leaves a small gap in it, not a second chorus ([#59]).
- **Chorus collapse ([#47]):** a chorus that repeats an earlier one word for word and
  chord for chord (blank lines aside) can print as its label alone, beside the rule.
  Only the fit's late steps do this, for a song that needs it to fit on one page
  ([#48]), because some players like the words in front of them.

### The chord diagram column

- **Down the right of the page,** headed by the book's tuning (GCEA). One diagram per
  fingering, in the order the song first uses them. Names that share a fingering
  (Bdim7, Ddim7, Fdim7) share a diagram, with each name on its own line above it.
- **About 8.5mm per diagram,** names about 6.3pt ([#46]), so the lyrics get the width.
  One column for up to 12 diagrams, two above that ([#4], [#48]): 12 fit down the page
  even when every diagram has three names. The column repeats on every
  page of the song.
- **The column is dropped,** leaving the chord names in the lyrics, when ([#4], [#48]):
  - the song fits on one page at no step of the [fit](#fitting-a-song-on-one-page)
    with it, but does at some step without it; or
  - the song has more than 12 diagrams and runs over a page.

  A page turn mid-song costs a player more than the diagrams do. These rules are
  `choose_fit` and `diagram_columns` in `book.py`.
  `--chords off` drops every column; set lists leave the columns off unless asked.
- **The Reference charts** draw the same diagrams at a larger size.

### Running onto another page

- **"Continues on page N →",** 11pt bold red, sits just above the strip on every page
  of a song but its last. Lyrics run down to just above it.

| Name | In | Value | What it does |
|---|---|---|---|
| `top-m` | `layout/book.typ` | `19mm` | Where the body starts; the title line sits above it, in the header. |
| `title-w` | `layout/book.typ` | `page-w - 2 * side - 16mm` | The title line's width: the page less its margins, and room for the page number. |
| `body-size` | `layout/book.typ` | `13pt` | Lyric size. |
| `block-gap` | `layout/book.typ` | `1.2em`, less `3pt` | Space around each section (with `--mid-word-chords above`, `2em` less `3pt`). |
| `max-unbroken-lines` | `layout/book.typ` | `16` | The longest section that never splits across pages. |
| `diagram-w` | `layout/book.typ` | `8.5mm` | Width of each song diagram, and so of the column. |
| `song-scale` | `layout/book.typ` | `diagram-w / 15mm` | Scales the drawn diagram to the cell, about 0.57. |
| `MAX_DIAGRAMS` | `book.py` | `12` | Up to this many diagrams take one column; above it, two, and the column is dropped if the song runs over a page. |

## Fitting a song on one page

A player can't turn a page mid-song, so each song is set at the first step of this
table at which it fits on one page ([#48]). Most songs stop at step 0. The decisions
behind it are in [ADR-0004](adr/0004-fitting-songs-on-one-page.md).

| Step | Lyrics | Spacing, baseline to baseline | Repeated choruses |
|---|---|---|---|
| 0 | 13pt | about 17.1pt | in full |
| 1 | 13pt | 15pt | in full |
| 2 | 12pt | about 13.8pt | in full |
| 3 | 12pt | about 13.8pt | [collapsed](#choruses) |
| 4 | 11.5pt | about 13.3pt | collapsed |

- **A step applies to the whole song:** the lyrics, their chord names, the chorus
  labels and the gaps between sections scale together. The title line, the credit
  line and the diagrams stay the same size.
- **The diagram column goes last.** A song tries every step with its
  [column](#the-chord-diagram-column), then every step again without it.
- **A song that fits at no step goes back to step 0,** and runs onto another page with
  its column, unless it has more than 12 diagrams. If there's a page turn anyway, the
  most readable setting wins.
- **Measured, not estimated:** `render.py` has Typst lay out every song at every step,
  with and without its column, in one pass, then `choose_fit` in `book.py` picks each
  song's step. The steps are `fit-steps` in `layout/book.typ`.
- **The fit report** (`make fit-report`) counts the songs at each step and names those
  past step 0. Each book records its songs' steps in an attachment, `fit.json`, for it
  to read.
- **There's no option to turn the fit off.** `render.py` says where one would go.

| Name | In | Value | What it does |
|---|---|---|---|
| `body-leading` | `layout/book.typ` | `0.65em` | Space between lines at step 0, and on pages other than songs: about 17.1pt baseline to baseline at 13pt. With `--mid-word-chords above`, lines are 0.5em further apart at every step. |
| `tight-leading` | `layout/book.typ` | `0.485em` | Space between lines from step 1: 15pt baseline to baseline at 13pt, closing up with smaller text. |
| `small-size` | `layout/book.typ` | `12pt` | Lyric size at steps 2 and 3. |
| `smallest-size` | `layout/book.typ` | `11.5pt` | Lyric size at step 4. Lyrics are never smaller. |

## Index

Margins, page number and strip are as on [every page](#every-page).

```
┌────────────────────────────────────────────────────────────────┐
│ Index                                                      2   │ ← heading, first page only
│                                                                │
│ A Angels From The Re… Smart  3 │ S Silent Night  Gruber     41 │
│   Away In A Manger  Murray   4 │ T The First Nowell         42 │
│ B Bring A Torch, Jeannette…  5 │ W What Child Is This?  Dix 43 │
│   …                            │   …                           │
│   (37 rows a column)           │                               │
│                                                                │
│ ≡   A  B  C  D  …  Z   ▦                                       │
└────────────────────────────────────────────────────────────────┘
  ↑ letters in a gutter: two-column indexes only. Long titles are cut short with "…".
```

- **Songs only, A to Z by title** (by `{sorttitle}` where a song has one), in a set
  list too. Reference and Credits aren't listed: Reference is in the strip, and both
  are in the bookmarks ([#49]).
- **One line per song,** 18pt apart, no rules: the title (12pt), the artist (9.5pt
  grey) and the page number on the right (grey). The whole row is one link to the
  song, and in a song library the song's title and page number link back to it.
- **Rows never wrap.** A title or artist too long for its row is cut short with "…".
  The artist always keeps up to 20mm, so songs with the same title can still be told
  apart ([#49]); the title gets the rest. In a two-column index that leaves about 24
  characters of a title that has an artist.
- **Pages are laid out by count, not measured:** because rows never wrap, a column
  holds exactly 37 rows on every page. Each page keeps the heading's room, which
  keeps the first row clear of the page number.
  - **37 songs or fewer:** one column, on one page.
  - **More:** two columns, 74 songs a page, with the last page's columns split evenly.
    148 songs fit on two pages.
- **Letters only with two columns ([#62]):** each letter, red and bold, sits in a
  gutter beside the first song that starts with it, to help find a place in a long
  index. A one-page index has no letters and no gutter.
- **The heading is just "Index".** The book's song count is on the title page, beside
  the edition date ([#49]).
- `--index off` leaves the index out; set lists leave it out unless asked.

| Name | In | Value | What it does |
|---|---|---|---|
| `index-row-h` | `layout/book.typ` | `18pt` | Row spacing, and the height of each row's tap target. At up to 20pt, a column still holds 34 rows: 136 songs on two pages. |
| `index-top` | `layout/book.typ` | `16mm` | Top margin of index pages. |
| `index-head-h` | `layout/book.typ` | `14mm` | Room for the heading, kept on every index page. |
| `index-gap` | `layout/book.typ` | `8mm` | Space between the two columns. |
| `letter-w` | `layout/book.typ` | `5mm` | The letters' gutter, in a two-column index. |
| `number-w` | `layout/book.typ` | `9mm` | Room kept for the page number at the end of each row. |
| `index-rows` | `layout/book.typ` | 37 (worked out from the values above) | Rows per column on every index page. |

[#4]: https://github.com/sam-tmts/strumbook/issues/4
[#28]: https://github.com/sam-tmts/strumbook/issues/28
[#46]: https://github.com/sam-tmts/strumbook/issues/46
[#47]: https://github.com/sam-tmts/strumbook/issues/47
[#48]: https://github.com/sam-tmts/strumbook/issues/48
[#49]: https://github.com/sam-tmts/strumbook/issues/49
[#50]: https://github.com/sam-tmts/strumbook/issues/50
[#59]: https://github.com/sam-tmts/strumbook/issues/59
[#61]: https://github.com/sam-tmts/strumbook/issues/61
[#62]: https://github.com/sam-tmts/strumbook/issues/62
