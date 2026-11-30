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
        description=f"Build a book for a tablet: {FORM}. BOOK is a StrumBook file "
        "(.strumbook.toml) or a folder of songs (.cho files). Options here override "
        "the StrumBook file's [build] settings.",
        add_help=False,  # so that -h has our own words
    )
    parser.add_argument("-h", "--help", action="help", help="show this help")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('strumbook')}",
        help="show StrumBook's version",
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
        help="where to write the book (default: the StrumBook file's or folder's "
        "name, ending .pdf, in the folder you're in)",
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
        help="song-library (every song, A to Z; the default) or set-list (songs in "
        "the order you'll play them). The defaults below are a song library's.",
    )

    def on_off(option: str, what: str, default: str) -> None:
        parser.add_argument(
            f"--{option}", choices=_ON_OFF, help=f"include {what} ({default})"
        )

    off_in_set_list = "default on; off in a set list"
    on_off("title-page", "the title page", "default on")
    on_off("chords", "chord shapes beside each song", off_in_set_list)
    on_off("index", "the index", off_in_set_list)
    on_off("navigation", "the strip of links along the bottom", off_in_set_list)
    # The Reference options are one family, so --help lists them together.
    on_off(
        "reference",
        "Reference at the back: chord shapes and the notes in each chord",
        off_in_set_list,
    )
    on_off("reference-notes", "the notes in each chord, in Reference", "default on")
    parser.add_argument(
        "--reference-charts",
        type=_tuning_list,
        metavar="TUNINGS",
        help="a chord shapes page in Reference for each of these tunings, in order, "
        "such as GCEA,DGBE (default: the book's own tuning)",
    )
    on_off("credits", "Credits", off_in_set_list)
    on_off(
        "set-breaks",
        "a page before each set in a set list",
        "default: on when it has two or more sets, or spares",
    )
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
        help="the tuning for chord shapes: standard GCEA (the default; also written "
        "ukulele) or baritone DGBE (also written baritone), in any case",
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
        help="tags let screen readers read the book aloud (default on); off roughly "
        "halves the file size",
    )
    # Intermixed, so that options may come before, between or after the arguments.
    args = parser.parse_intermixed_args(argv)
    if args.book is None:
        return _usage_error(f"no StrumBook file or folder given: write {FORM}")
    if args.extra:
        return _usage_error(
            f"too many names ({', '.join(args.extra)}): put a name with spaces in "
            f"quotes, and write {FORM}"
        )
    if args.output is None:
        name = args.book.name if _is_book_file(args.book) else args.book.resolve().name
        args.output = Path(
            name.removesuffix(".toml").removesuffix(".strumbook") + ".pdf"
        )
    elif args.output.suffix.lower() != ".pdf":
        return _usage_error(
            f"the book's file name, {args.output}, needs to end in .pdf: write {FORM}"
        )

    # Imported here so that --help works without the renderer.
    from strumbook.render import render

    today = date.today()
    built = f"{today.day} {today:%B %Y}"
    try:
        if _is_book_file(args.book):
            recipe = read_book_file(args.book, args.type)
        elif args.type == "set-list":
            raise BuildError(
                f"{args.book}/ is a folder, and a set list needs a StrumBook file "
                "that lists its sets: use --type song-library, or write a StrumBook "
                "file with [[songs.set]] tables"
            )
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
            f"reference-charts lists {t} twice: the book has one chart for it"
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


def _usage_error(message: str) -> int:
    """A mistake in the command line's shape, said with how to write it."""
    print(f"error: {message}", file=sys.stderr)
    return 2


def _tuning_list(value: str) -> list[str]:
    """--reference-charts: comma-separated tuning names, in any case."""
    found = tunings(value.split(","))
    if found is None:
        *most, last = TUNINGS
        raise argparse.ArgumentTypeError(
            f"{value!r} isn't a list of tunings: use {', '.join(most)} or {last}, "
            "separated by commas, such as GCEA,DGBE"
        )
    return found
