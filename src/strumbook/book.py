"""The book model: songs in order, and the rules for their chord diagrams.

It knows nothing about pages; the renderer groups each song's chords into diagrams in
the book's tuning, measures songs and asks `choose_fit`.
"""

import unicodedata
from dataclasses import dataclass
from pathlib import Path

from strumbook.chordpro import Block, Song, SongError, read_song
from strumbook.chords import shape

# The chord shapes page: a row per root (flats except F#), a column per type.
CHART_ROOTS = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
CHART_TYPES = ("", "m", "7", "maj7", "m7", "sus2", "sus4", "aug", "dim7")
# Up to this many diagrams take one column: 12 fit down a page even if every one has
# three names. Above it, two columns, dropped if the song runs onto a second page.
MAX_DIAGRAMS = 12


class BuildError(Exception):
    """A problem the person building the book can fix; shown without a traceback."""


@dataclass(frozen=True)
class Diagram:
    """One fingering, labelled with every chord name in the song that uses it."""

    names: tuple[str, ...]
    frets: tuple[int, ...]


@dataclass(frozen=True)
class BookSong:
    song: Song
    id: str
    letter: str  # index group: A–Z, or "#" for sort titles that don't start with one


@dataclass(frozen=True)
class Section:
    """A set in a set list, or its spares: the next `count` songs in book order,
    which is why a book with sections is never sorted."""

    name: str  # "" for the unnamed set a pick list makes
    count: int
    running_time: str = ""
    notes: str = ""


@dataclass(frozen=True)
class Book:
    title: str
    songs: tuple[BookSong, ...]  # in book order
    warnings: tuple[str, ...]
    subtitle: str = ""
    notes: str = ""  # plain text; paragraphs separated by blank lines
    sources: tuple[tuple[str, str], ...] = ()  # for Credits: (name, link or "")
    sections: tuple[Section, ...] = ()  # a set list's sets and spares, in order
    image: Path | None = None  # for the title page; render.py reads it
    links: tuple[tuple[str, str], ...] = ()  # for the title page: (label, address)
    # The "no chord shape for X" warnings: a subset of `warnings`, which matter only in a
    # book with diagrams.
    missing_diagrams: tuple[str, ...] = ()


def group_diagrams(chord_names: list[str], tuning: str = "GCEA") -> list[Diagram]:
    """One diagram per fingering in `tuning`, in order of first use; unknown chords
    left out."""
    by_frets: dict[tuple[int, ...], list[str]] = {}
    for name in chord_names:
        frets = shape(name, tuning)
        if frets is not None and name not in by_frets.setdefault(frets, []):
            by_frets[frets].append(name)
    return [Diagram(tuple(names), frets) for frets, names in by_frets.items()]


def chorus_repeats(blocks: tuple[Block, ...]) -> list[bool]:
    """For each block, whether it's a chorus that repeats an earlier chorus in the
    same song word for word, chords included. Gaps (blank lines) don't count."""
    seen = set()
    repeats = []
    for block in blocks:
        words = tuple(line for line in block.lines if line)
        repeats.append(block.chorus and words in seen)
        if block.chorus:
            seen.add(words)
    return repeats


def chord_chart(tuning: str) -> list[tuple[str, list[tuple[int, ...] | None]]]:
    """The chord shapes page: each root with the shape of each type in `tuning`."""
    return [
        (root, [shape(root + kind, tuning) for kind in CHART_TYPES])
        for root in CHART_ROOTS
    ]


def choose_fit(diagrams: int, pages: dict[tuple[int, bool], int]) -> tuple[int, bool]:
    """The fit step a song is set at, and whether it keeps its diagram column, given
    its page count at each (step, with column) layout (ADR-0004). It takes the first
    step that fits on one page with its column, then without it; a song that fits at
    no step goes back to step 0, keeping its column unless it has more than
    MAX_DIAGRAMS. With no column to try, `pages` holds only `False`. The chord names
    in the lyrics always stay."""
    steps = sorted({step for step, _ in pages})
    tries = [True, False] if diagrams and (0, True) in pages else [False]
    for keep in tries:
        for step in steps:
            if pages[step, keep] == 1:
                return step, keep
    return 0, tries[0] and diagrams <= MAX_DIAGRAMS


def diagram_columns(diagrams: int) -> int:
    """One column of diagrams for up to MAX_DIAGRAMS, two above that."""
    return 0 if diagrams == 0 else 1 if diagrams <= MAX_DIAGRAMS else 2


def index_letter(title: str) -> str:
    first = unicodedata.normalize("NFKD", title.strip()[:1])[:1].upper()
    return first if "A" <= first <= "Z" else "#"


def song_files(folder: Path) -> list[Path]:
    """The .cho files in `folder`, by name. Hidden files are skipped, such as the
    "._Song.cho" files macOS leaves on USB sticks."""
    return sorted(p for p in folder.glob("*.cho") if not p.name.startswith("."))


def read_book(folder: Path, title: str | None = None) -> Book:
    """Read every .cho file in `folder`. The title defaults to the folder's name."""
    if not folder.is_dir():
        raise BuildError(
            f"there's no StrumBook file or folder called {folder}: check the name"
        )
    paths = song_files(folder)
    if not paths:
        raise BuildError(
            f"no songs in {folder}/ (StrumBook reads files ending in .cho). If "
            "they're in a folder inside it, point StrumBook there instead."
        )
    return make_book(folder.resolve().name if title is None else title, paths)


def make_book(
    title: str,
    paths: list[Path],
    *,
    subtitle: str = "",
    notes: str = "",
    sources: tuple[tuple[str, str], ...] = (),
    sections: tuple[Section, ...] = (),
    image: Path | None = None,
    links: tuple[tuple[str, str], ...] = (),
    warnings: tuple[str, ...] = (),
) -> Book:
    """A book of the songs in `paths`, sorted by title, or with sections in the order
    given."""
    songs: list[tuple[Song, Path]] = []
    found: list[str] = list(warnings)
    missing: list[str] = []
    skipped: dict[str, list[str]] = {}
    for path in paths:
        try:
            song = read_song(path)
        except SongError as e:
            raise BuildError(str(e)) from None
        songs.append((song, path))
        for name in song.skipped:
            skipped.setdefault(name, []).append(song.title)
        # Every tuning's table has the same chords, so any table will do.
        undrawn = [
            f"{song.title}: no chord shape for {name}, so it has no diagram; its "
            "name stays in the lyrics"
            for name in song.chords
            if shape(name) is None
        ]
        found += undrawn
        missing += undrawn
    for name, titles in sorted(skipped.items()):
        if len(titles) == 1:
            found.append(
                f"{titles[0]}: StrumBook doesn't know {{{name}}}, so it left it out"
            )
        else:
            found.append(
                f"{{{name}}} in {len(titles)} songs, starting with {titles[0]}: "
                "StrumBook doesn't know it, so it left it out"
            )

    if not sections:
        songs.sort(key=lambda s: (*sort_key(s[0]), s[1]))
    return Book(
        title=title,
        songs=tuple(
            BookSong(song, f"s{i}", index_letter(song.sort_title))
            for i, (song, _) in enumerate(songs)
        ),
        warnings=tuple(found),
        missing_diagrams=tuple(missing),
        subtitle=subtitle,
        notes=notes,
        sources=sources,
        sections=sections,
        image=image,
        links=links,
    )


def sort_key(song: Song) -> tuple[str, str]:
    """A to Z by sort title, ignoring case, with "#" first."""
    return index_letter(song.sort_title), song.sort_title.casefold()
