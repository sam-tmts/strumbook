"""The command-line interface: `strumbook BOOK [OUTPUT.pdf]`."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from importlib.metadata import version
from pathlib import Path

from strumbook.book import BuildError, read_book
from strumbook.bookfile import CHOICES, TYPES, BookFile, read_book_file
from strumbook.chords import TUNINGS, tuning, tunings

_ON_OFF = {"on": True, "off": False}
FORM = "strumbook BOOK [OUTPUT.pdf]"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="strumbook",
        description=f"Build a tablet songbook PDF: {FORM}. BOOK is a StrumBook file "
        "(.strumbook.toml) or a folder of .cho songs. Options given here override "
        "the StrumBook file's [build] settings.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('strumbook')}"
    )
    parser.add_argument(
        "book",
        nargs="?",
        type=Path,
        metavar="BOOK",
        help="a StrumBook file or a folder of songs",
    )
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        metavar="OUTPUT.pdf",
        help="the PDF to write (default: the book's name with .pdf, in this folder)",
    )
    # Catches a third argument, so that it gets a friendly error.
    parser.add_argument("extra", nargs="*", help=argparse.SUPPRESS)
    parser.add_argument(
        "--title",
        help="the book's title (default: the StrumBook file's title, or the folder's name)",
    )
    parser.add_argument(
        "--edition",
        help='the edition line on the title page (default: "Last updated" and today\'s '
        "date)",
    )
    parser.add_argument(
        "--type",
        choices=list(TYPES),
        help="song-library (A to Z, the default) or set-list (a gig's running "
        "order); the defaults below are for song-library",
    )

    def on_off(option: str, what: str, default: str) -> None:
        parser.add_argument(
            f"--{option}", choices=_ON_OFF, help=f"include {what} (default {default})"
        )

    on_off("title-page", "the title page", "on")
    on_off("chords", "chord diagrams on song pages", "on; set-list off")
    on_off("index", "the index", "on; set-list off")
    on_off("navigation", "the strip of links along the bottom", "on; set-list off")
    # The Reference options are one family, so --help lists them together.
    on_off(
        "reference", "the Reference pages: chord shapes and notes", "on; set-list off"
    )
    on_off("reference-notes", "the notes in each chord, in Reference", "on")
    parser.add_argument(
        "--reference-charts",
        type=_tuning_list,
        metavar="TUNINGS",
        help="a chord shapes page in Reference for each of these tunings, in order, "
        "such as GCEA,DGBE (default: the book's own tuning)",
    )
    on_off("credits", "Credits", "on; set-list off")
    on_off("set-breaks", "a page before each set", "set-list: on for 2+ sets or spares")
    parser.add_argument(
        "--mid-word-chords",
        choices=CHOICES["mid-word-chords"],
        help="draw a chord inside a word inline (default), or above the word so "
        "search finds the whole word",
    )
    parser.add_argument(
        "--tuning",
        type=lambda value: tuning(value) or value,
        choices=CHOICES["tuning"],
        help="the chord shapes: GCEA or ukulele (the default), or DGBE or baritone, "
        "in any case",
    )
    parser.add_argument(
        "--slash-chords",
        choices=CHOICES["slash-chords"],
        help="simplify (Am/C prints as Am when the bass is already in the chord) or "
        "as-written (default: simplify for GCEA, as-written for DGBE)",
    )
    parser.add_argument(
        "--pdf-tags",
        choices=_ON_OFF,
        help="tag the PDF for screen readers (default on); off makes it smaller",
    )
    # Intermixed, so that options may come before, between or after the arguments.
    args = parser.parse_intermixed_args(argv)
    if args.book is None:
        return _usage_error("no book given")
    if args.extra:
        return _usage_error(f"too many arguments ({', '.join(args.extra)})")
    if args.output is None:
        name = args.book.name if _is_book_file(args.book) else args.book.resolve().name
        args.output = Path(
            name.removesuffix(".toml").removesuffix(".strumbook") + ".pdf"
        )
    elif args.output.suffix.lower() != ".pdf":
        return _usage_error(f"the output, {args.output}, doesn't end in .pdf")

    # Imported here so that --help works without the renderer.
    from strumbook.render import render

    today = date.today()
    built = f"{today.day} {today:%B %Y}"
    try:
        if _is_book_file(args.book):
            recipe = read_book_file(args.book, args.type)
        elif args.type == "set-list":
            raise BuildError("the set-list type needs a StrumBook file with sets")
        else:  # the shortcut: every song in one folder
            recipe = BookFile(read_book(args.book), "song-library", None, {})
        book = recipe.book
        if args.title is not None:
            book = replace(book, title=args.title)
        # Settings layers: the type's defaults, the StrumBook file's [build], then
        # options given here.
        given = {
            key: _ON_OFF.get(value, value) if isinstance(value, str) else value
            for key in TYPES["song-library"]
            if (value := getattr(args, key.replace("-", "_"))) is not None
        }
        settings = {**TYPES[recipe.type], **recipe.build, **given}
        # A book without diagrams doesn't need to hear which chords have none.
        shown = [
            w
            for w in book.warnings
            if settings["chords"] or w not in book.missing_diagrams
        ]
        # One chart per tuning, at its first place in the list.
        charts = settings["reference-charts"] or [settings["tuning"]]
        settings["reference-charts"] = list(dict.fromkeys(charts))
        shown += [
            f"reference-charts lists {t} more than once; it gets one chart"
            for t in settings["reference-charts"]
            if charts.count(t) > 1
        ]
        for warning in shown:
            print(f"warning: {warning}", file=sys.stderr)
        edition = args.edition or recipe.edition or built
        render(
            book,
            args.output,
            settings,
            kind=recipe.type,
            edition=edition,
            built=built,
        )
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    songs, warnings = len(book.songs), len(shown)
    print(
        f"Wrote {args.output}: {songs} song{'s' if songs != 1 else ''}, "
        f"{warnings} warning{'s' if warnings != 1 else ''}"
    )
    return 0


def _is_book_file(book: Path) -> bool:
    """A StrumBook file, rather than a folder of songs."""
    return book.is_file() or book.suffix == ".toml"


def _usage_error(problem: str) -> int:
    """A mistake in the command line's shape: say what's wrong and how to write it."""
    print(f"error: {problem}; write {FORM}", file=sys.stderr)
    return 2


def _tuning_list(value: str) -> list[str]:
    """--reference-charts: comma-separated tuning names, in any case."""
    found = tunings(value.split(","))
    if found is None:
        names = ", ".join(TUNINGS)
        raise argparse.ArgumentTypeError(
            f"{value!r} isn't a list of tunings: use {names}, such as GCEA,DGBE"
        )
    return found
