# Writing guide

How StrumBook sounds, for anyone writing words that people using it will read: the user
docs, `--help`, the messages StrumBook prints, and the words it puts in the books
themselves. Developer docs follow it loosely; everything a book maker or a player reads
follows it closely.

## Who we write for

The **book maker**: whoever puts the songbook together for a ukulele group or a band.
They run the group, love the music, and want the book to work wherever the group plays,
from a church hall to a noisy pub.

- **Comfortable at a command line, not a coder.** They'll happily type
  `strumbook carols.strumbook.toml`, but they've never heard of Python packaging
  and don't want to.
- **Reading at home, unhurried**, with a cup of tea and a book to make for Thursday.
- **Busy and practical.** They want the answer, then the reason if they're curious.

The **player** holds the book on a tablet in a cramped pub. They never see the docs,
only the words StrumBook prints in the book ("About this book", "Spares and encores").
Those words get the same care.

## Our voice

Warm, plain and direct, with a grin.

| We're | Not | What that means |
|---|---|---|
| **Playful** | Sterile | Enjoy the words. A light touch, a well-placed pun, an example that makes someone smile. The joke never costs the reader the answer. |
| **Confident** | Salesy | Say what StrumBook does and stop. No "powerful", "seamless" or exclamation marks. Let the book on the tablet do the persuading. |
| **Direct** | Rude | Lead with the answer. Say "do this", not "you may wish to consider". Never blame the reader, never make them feel slow. |
| **Clear** | Tech-speak | Plain words a group leader uses. A technical term only when they'll need it, explained the first time. |

Australian in spirit, not in slang: plain, unambiguous, warm but direct, and allergic
to waffle. Never a cliché: if a phrase arrives ready-made, find a fresher or plainer one.
When play and clarity disagree, clarity wins.

## Tone by place

The voice never changes; how much we play does. The more someone needs an answer right
now, the less we play.

| Place | Reader's moment | Play | Tone |
|---|---|---|---|
| Overview and getting started | Willing, trying it for the first time | Plenty | Encouraging, step by step, a smile in the headings and examples |
| Examples | Copying something that works | Some | Example names and notes can be fun ("Carols on the green"); the settings stay plain |
| Reference | Looking one thing up | A little | Terse and exact. Play only in an intro line, never in an entry |
| Messages | Mid-task | None in errors | Say what happened, where, and what to do next. Calm, never alarming |
| Words in the book | Playing at the pub | A little | Short, friendly labels ("Spares and encores"); nothing to read twice |

Never play with errors, anything about privacy or copyright, or anything a reader must
get exactly right (a command, a file name, a default).

## Words

One name for each thing, used every time.

| Say | Meaning | Not |
|---|---|---|
| book | The PDF StrumBook makes | output, document, artifact |
| song library, set list | The two types of book (`song-library`, `set-list`) | reference book, setlist, gig file |
| StrumBook file | The `.strumbook.toml` file that says which songs go in a book and how to build it | book file, config, manifest, TOML file |
| song | One song in a collection | track, chart, sheet |
| collection | A folder of songs, on your computer or in a Git repository | repo, archive, library, database |
| build | Make a book from a StrumBook file or a folder | render, compile, generate |
| chord shapes | The diagrams of where your fingers go | fingerings, voicings, chord charts |
| standard (GCEA), baritone (DGBE) | The two tunings | tenor, soprano, re-entrant |
| Reference | The section at the back: chord shapes and the notes in each chord | appendix, theory section |

"Songbook" is fine as an everyday word ("every group needs a common songbook"), just
not as the name of a type.

Explain these once, the first time they appear on a page:

- **ChordPro**: a plain-text format for songs, with the chords written in square
  brackets inside the lyrics.
- **Git**: a way of keeping files in sync and tracking changes; GitHub is a website that
  hosts them.
- **TOML**: the simple `key = "value"` format StrumBook files are written in. After
  that, just say "StrumBook file".

Leave out "simply", "just", "easy" and "obviously" (they make anyone who's stuck feel
worse), "user" (say "you"), and "leverage", "utilise" or "powerful".

## Mechanics

- **Spelling:** British and Australian (colour, organise, centre). Dates as
  "26 November 2026", matching the edition line in the books.
- **Person:** "you" for the reader, "we" for the people making StrumBook. Contractions
  are welcome: they're warmer.
- **Sentences:** short (under 25 words), active, one idea each. The answer first, the
  reason after.
- **Headings:** sentence case, and they say what's below ("Pick a few songs", not
  "Song selection").
- **Commands:** in a code block, complete and ready to copy, one per block. Show what
  you'll see back when it helps.
- **Names:** the project is StrumBook. Write `strumbook` only where lowercase is the
  norm: the command you type, file and folder names, and the package name.
- **Lists:** for steps and for things that really are parallel. Everything else is
  prose.
- **Messages:** one per problem: what happened, where (file, line or song), and what to
  do next if there's something to do. No tracebacks.

## Before and after

**An opening line** (overview, plenty of play)

> Before: Tools for building songbooks for ukulele groups and bands from collections of
> ChordPro songs: tablet-friendly PDFs with a tappable index, searchable text and chord
> diagrams for each instrument.
>
> After: **Songbooks that work wherever your group plays: from a church hall or a noisy
> pub.** StrumBook turns your group's songs into a book made for a tablet. Tap a letter
> to find a song. Search for a lyric and actually find it. The chord shapes sit right
> beside the words.

It starts with the reader's problem, not our parts list. "ChordPro" and "collections"
can wait for the next paragraph.

**An option** (reference, a little play)

> Before: `--pdf-tags on|off`: tags help screen readers but make the PDF about twice the
> size (about 30 MB for 500 songs); `off` gives a smaller file.
>
> After: `--pdf-tags on|off` (default `on`). Tags let screen readers read the book
> aloud. They roughly double the file size: about 30 MB for 500 songs. Turn them `off`
> if the book's too big to email.

The default up front, one fact per sentence, and a reason someone would actually
change it.

**An error** (message, no play)

> Before: `error: no .cho files in carols`
>
> After: `error: no songs in carols/ (StrumBook reads files ending in .cho). If they're
> in a folder inside it, point StrumBook there instead.`

What's wrong in the reader's words, then the likeliest fix. Calm, no blame, no joke.
