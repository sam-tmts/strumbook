# ADR-0004: Fitting songs on one page

Status: Proposed. Date: 2026-11-30. Issue: #48.

## Context

A player holding a ukulele can't turn a page mid-song, so a song on one page is worth
a great deal. After #46, most songs fit on one page at 13pt, but some need a little
more room. Shrinking every song would make every song harder to read for the sake of
a few. Folding repeated choruses into a marker (#47) saves room too, but some players
like to have the words in front of them. Dropping a song's chord diagrams
([#4](https://github.com/sam-tmts/strumbook/issues/4)) also saves room, and loses
something players use.

## Decision

- **One page per song is the goal, and readability comes first.** Every song starts at
  13pt with today's spacing, and only a song that doesn't fit gets anything smaller.
  Lyrics are never set below 11.5pt.
- **The fit is one ordered table of steps.** Each step gives the lyric size, the
  spacing and whether repeated choruses collapse. Each song takes the first step at
  which it fits on one page:

  | Step | Size | Spacing, baseline to baseline | Chorus collapse |
  |---|---|---|---|
  | 0 | 13pt | about 17.1pt (as after #46) | off |
  | 1 | 13pt | 15pt | off |
  | 2 | 12pt | about 13.8pt | off |
  | 3 | 12pt | about 13.8pt | on |
  | 4 | 11.5pt | about 13.3pt | on |

  A step applies to the whole song: lyrics, inline chord names and chorus labels scale
  together, and the title line doesn't change.
- **Chorus collapse comes late,** only after the text has got smaller.
- **The diagram column goes only after every step has been tried with it.** A song
  tries steps 0–4 with its diagrams, then steps 0–4 again without them. The chord names
  always stay in the lyrics.
- **A song that fits at no step goes back to step 0,** keeping its diagrams unless it
  has too many (`MAX_DIAGRAMS`). If there's a page turn anyway, the most readable
  setting wins.
- **There's no option to turn the fit off, for now.** The code marks where one would
  plug in: forcing every song to step 0.
- **The fit is measured, not estimated.** Typst lays out each song at every step,
  with and without diagrams, in one measuring pass before the book is compiled. Each
  song's step is recorded in the PDF, so the fit report can show it.

## Consequences

- **Songs in one book can differ in size.** Most keep the default look; the few that
  needed room are a little smaller. That's the intended trade.
- **New ways to save room** (for example, two columns of lyrics,
  [#51](https://github.com/sam-tmts/strumbook/issues/51)) are added as rows in the table,
  in order of how much they cost readability, not as special cases.
- **Never go below 11.5pt.** A step smaller than that needs a new decision.
- **A song that fits nowhere isn't made shorter.** It may take more pages at step 0
  than it would at step 4, so it can have one more page turn. Readability wins.
- **Build time grows with the number of steps,** because each step is measured. It's
  still one extra Typst pass.
- **An option to turn the fit off** would force step 0. It would be one setting, in
  the usual three layers ([ADR-0003](0003-strumbook-files.md)).

## Alternatives considered

- **One smaller size for every song:** simplest, but it makes the 90 or so songs that
  already fit harder to read, to help a few dozen.
- **Collapse choruses everywhere:** saves the most room, but some players want the
  words in front of them. As a late step, it's used only where it's needed.
- **Drop diagrams before shrinking the text:** today's rule, before this decision.
  Diagrams help players learning a song, and 11.5pt is still easy to read, so the
  diagrams go last.
- **Shrink without limit until the song fits:** the text could become unreadable, and
  a page turn in a readable song is better than a song nobody can read.
- **Estimate the fit from line counts, without measuring:** faster, but wrapped lines,
  credit lines and sections that move whole to the next page make estimates wrong.
