"""Fit report: how many pages each song in a built book takes.

A developer tool for measuring layout changes; users never see it. Run it as
`make fit-report BOOK=path/to/book.pdf`.

Songs are the top-level bookmarks that the Index (or a set list's Running order) links
to, so title, set-break, reference and credits pages never count as songs. A book with
neither has no set breaks, so every bookmark but Title, Reference and Credits is a song.

Each song's fit step (ADR-0004) comes from the book's `fit.json` attachment, in book
order; a book built before the fit has none.
"""

import json
import logging
import sys
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import ArrayObject

CONTENTS = ("Index", "Running order")
STEPS = 5  # the fit's steps, 0 to 4: `fit-steps` in layout/book.typ (more if a book has them)
SECTIONS = ("Title", *CONTENTS, "Reference", "Credits")


def _pages(n: int) -> str:
    return f"{n} page" if n == 1 else f"{n} pages"


# In layout/book.typ the link strip runs 5-16mm above the foot of the page, and the
# body stops at `bottom-m` (26mm). A link whose top is below 21mm is in the strip.
STRIP_TOP = 21 * 72 / 25.4  # points


def _linked_pages(reader: PdfReader, page_numbers: range) -> set[int]:
    """The pages that links on the given pages point to, leaving out the link strip."""
    targets = set()
    for number in page_numbers:
        for ref in reader.pages[number].get("/Annots", []):
            annot = ref.get_object()
            if max(float(annot["/Rect"][1]), float(annot["/Rect"][3])) < STRIP_TOP:
                continue
            action = annot.get("/A")
            dest = annot.get("/Dest", action.get_object().get("/D") if action else None)
            if dest is None:
                continue
            dest = dest.get_object()
            if isinstance(dest, ArrayObject):
                targets.add(reader.get_page_number(dest[0].get_object()))
            else:
                named = reader.named_destinations[str(dest)]
                targets.add(reader.get_destination_page_number(named))
    return targets


def report(reader: PdfReader) -> str:
    top = [item for item in reader.outline if not isinstance(item, list)]
    starts = [reader.get_destination_page_number(item) for item in top]
    ends = starts[1:] + [len(reader.pages)]
    # A list, not a dict: two songs may share a title.
    spans = [
        (item.title, range(s, e)) for item, s, e in zip(top, starts, ends, strict=True)
    ]

    index = next((r for t, r in spans if t == "Index"), range(0))
    contents = [r for t, r in spans if t in CONTENTS]
    if not spans:
        raise ValueError("no bookmarks")
    songs = [(t, r) for t, r in spans if t not in SECTIONS]
    if contents:  # leaves out set breaks, which every set list's Running order skips
        linked = set().union(*(_linked_pages(reader, r) for r in contents))
        songs = [(t, r) for t, r in songs if r.start in linked]
    songs = [(t, len(r)) for t, r in songs]

    one = sum(1 for _, n in songs if n == 1)
    two = sum(1 for _, n in songs if n == 2)
    more = sum(1 for _, n in songs if n >= 3)
    over = [f"  {t}: {_pages(n)}" for t, n in songs if n > 1]
    steps = _steps(reader)
    lines = [
        f"Pages: {len(reader.pages)}",
        f"Index pages: {len(index)}",
        f"Songs: {len(songs)}",
        f"  1 page: {one}",
        f"  2 pages: {two}",
        f"  3 or more pages: {more}",
        "Over one page:" if over else "Over one page: none",
        *over,
    ]
    if steps is None:
        lines.append("Fit: not recorded")
    elif len(steps) != len(songs):
        lines.append(
            f"Fit: recorded for {len(steps)} songs, but the book has {len(songs)}"
        )
    else:
        past = [f"  {t}: step {k}" for (t, _), k in zip(songs, steps, strict=True) if k]
        shown = max(STEPS, max(steps, default=0) + 1)
        lines += [
            "Fit:",
            *(f"  step {k}: {steps.count(k)}" for k in range(shown)),
            "Past step 0:" if past else "Past step 0: none",
            *past,
        ]
    return "\n".join(lines)


def _steps(reader: PdfReader) -> list[int] | None:
    """Each song's fit step, in book order, or None if the book doesn't record them."""
    try:
        steps = json.loads(reader.attachments["fit.json"][0])
    except (KeyError, IndexError, ValueError):
        return None
    return steps


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(
            "error: give one built book: make fit-report BOOK=book.pdf", file=sys.stderr
        )
        return 2
    logging.getLogger("pypdf").setLevel(logging.ERROR + 1)  # our own error says it
    path = Path(argv[0])
    if not path.is_file():
        print(f"error: {path} doesn't exist: build the book first", file=sys.stderr)
        return 1
    try:
        reader = PdfReader(path)
        text = report(reader)
    except (PdfReadError, ValueError):
        print(f"error: {path} isn't a book StrumBook built", file=sys.stderr)
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
