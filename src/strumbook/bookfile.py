"""StrumBook files: a TOML recipe for one book, naming its sources, songs and settings.

See docs/user/reference.md for the format.
"""

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from strumbook.book import Book, BuildError, Section, make_book, song_files
from strumbook.chords import TUNINGS, tuning, tunings
from strumbook.sources import SIGN_IN, fetch

# Each type's default settings, which a StrumBook file gives under [book]; the first
# layer of three.
# set-breaks None means: on when a set list has more than one set, or spares.
# slash-chords None means: simplify for GCEA, as written for DGBE.
# reference-charts None means: one chart, in the book's tuning.
TYPES = {
    "song-library": {
        "title-page": True,
        "chords": True,
        "index": True,
        "navigation": True,
        "reference": True,
        "reference-notes": True,
        "reference-charts": None,
        "credits": True,
        "set-breaks": False,
        "mid-word-chords": "inline",
        "pdf-tags": True,
        "tuning": "GCEA",
        "slash-chords": None,
    },
    "set-list": {
        "title-page": True,
        "chords": False,
        "index": False,
        "navigation": False,
        "reference": False,
        "reference-notes": True,
        "reference-charts": None,
        "credits": False,
        "set-breaks": None,
        "mid-word-chords": "inline",
        "pdf-tags": True,
        "tuning": "GCEA",
        "slash-chords": None,
    },
}
CHOICES = {
    "mid-word-chords": ("inline", "above"),
    "slash-chords": ("simplify", "as-written"),
    "tuning": tuple(TUNINGS),
}

_BOOK_KEYS = {"title", "type", "edition", "subtitle", "image", "notes", "links"}
_LINK_KEYS = {"label", "url"}
_SOURCE_KEYS = {"path", "git", "pin", "folder", "link"}
_SONGS_KEYS = {"include", "pick", "exclude", "set", "spares"}
_SET_KEYS = {"name", "songs", "running-time", "notes"}
SPARES = "Spares and encores"
_NAME = re.compile(r"[a-z0-9-]+")
_DOCS = "https://github.com/sam-tmts/strumbook/blob/main/docs/user/reference.md#strumbook-files"
# Where tomllib says it stopped: the end of its message on Python 3.12, which has no
# lineno attribute. No line or column means the end of the file.
_AT = re.compile(r"\s*\(at (?:line (\d+), column (\d+)|end of document)\)$")
# Likely slips on the line tomllib stopped at, each matching a key and a value.
_CHORDPRO = re.compile(r"\{\s*([\w-]+)\s*:\s*(.*?)\s*\}")  # {title: Carols}
_COLON = re.compile(r"([\w-]+)\s*:\s*(.*)")  # title: Carols
_UNQUOTED = re.compile(r"([\w-]+)\s*=\s*([^\s\"'\[{].*)")  # title = Carols
# Settings that are true or false, written on or off on the command line.
_ON_OFF = {k for k, v in TYPES["song-library"].items() if isinstance(v, bool)}
_SETTINGS = set(TYPES["song-library"])


@dataclass(frozen=True)
class BookFile:
    book: Book
    type: str
    edition: str | None
    settings: dict[str, object]  # the settings under [book], checked


def read_book_file(path: Path, kind: str | None = None) -> BookFile:
    """Read a StrumBook file; `kind`, a type from the command line, overrides its own."""
    try:
        text = path.read_text(encoding="utf-8-sig")
        data = tomllib.loads(text)
    except UnicodeDecodeError:
        raise BuildError(
            f"{path.name} isn't saved as UTF-8 text: save it as UTF-8 in your text "
            "editor"
        ) from None
    except OSError as e:
        raise BuildError(f"can't read {path}: {e.strerror}") from None
    except tomllib.TOMLDecodeError as e:
        raise BuildError(_toml_error(path.name, text, e)) from None

    # Everything wrong with the file itself starts with its name; a song's own
    # problem, found by make_book, names the song's file instead.
    try:
        if "build" in data:  # its settings moved under [book] (#74)
            raise BuildError(
                "[build] is now part of [book]: move its settings under [book], above "
                "the next table"
            )
        warnings = _unknown(data, {"book", "sources", "songs"}, "")
        book = _table(data, "book")
        warnings += _unknown(book, _BOOK_KEYS | _SETTINGS, "[book]")
        title = _text(book, "title", "[book]")
        if not title:
            raise BuildError('the book needs a title: add title = "…" under [book]')
        kind = kind or _text(book, "type", "[book]") or "song-library"
        image, links = _image(book, path.parent), _links(book, warnings)
        if kind not in TYPES:
            raise BuildError(
                f'[book] type "{kind}" isn\'t a type of book: use {_either(TYPES)}'
            )

        settings = {k: v for k, v in book.items() if k in _SETTINGS}
        if isinstance(settings.get("tuning"), str):  # any case, and its synonyms
            settings["tuning"] = tuning(settings["tuning"]) or settings["tuning"]
        if "reference-charts" in settings:  # a list of tunings, in order
            charts = tunings(settings["reference-charts"])
            if charts is None:
                raise BuildError(
                    '[book] reference-charts needs a list of tunings, such as ["GCEA", '
                    f'"DGBE"], each {_either(TUNINGS)}'
                )
            settings["reference-charts"] = charts
        for key, value in settings.items():
            if key == "reference-charts":
                continue
            expected = CHOICES.get(key)
            if expected is None and not isinstance(value, bool):
                raise BuildError(f"[book] {key} must be true or false")
            if expected is not None and value not in expected:
                raise BuildError(f"[book] {key} must be {_either(expected)}")

        sources = _table(data, "sources")
        if not sources:
            raise BuildError(
                'there are no collections: add a [sources.NAME] table with path = "…" '
                'or git = "…"'
            )
        folders, credits, pins = {}, [], {}
        for name, source in sources.items():
            if not _NAME.fullmatch(name):
                raise BuildError(
                    f"[sources.{name}]: a collection's name can use only lower-case "
                    "letters, digits and hyphens, such as [sources.carols-1]"
                )
            if not isinstance(source, dict):
                raise BuildError(
                    f'[sources.{name}] must be a table of settings, such as path = "…"'
                )
            folder, link, more = _source(name, source, path.parent)
            folders[name] = folder
            warnings += more
            credits.append((name, link))
            # Sources sharing an address share one checkout, so they must agree on its pin.
            url, pin = source.get("git"), source.get("pin")
            if url and pins.setdefault(url, pin) != pin:
                raise BuildError(
                    f"two collections use git address {url} with different pins: give "
                    "them the same pin"
                )

        songs = _table(data, "songs")
        warnings += _unknown(songs, _SONGS_KEYS, "[songs]")
        if kind == "set-list":
            chosen, sections = _set_list(songs, folders, warnings)
        else:
            chosen, sections = _song_library(songs, folders, warnings), ()
        subtitle = _text(book, "subtitle", "[book]")
        notes = _text(book, "notes", "[book]")
        edition = _text(book, "edition", "[book]") or None
    except BuildError as e:
        raise BuildError(f"{path.name}: {e}") from None
    return BookFile(
        book=make_book(
            title,
            chosen,
            subtitle=subtitle,
            notes=notes,
            sources=tuple(credits),
            sections=sections,
            image=image,
            links=links,
            warnings=tuple(f"{path.name}: {w}" for w in warnings),
        ),
        type=kind,
        edition=edition,
        settings=settings,
    )


def _song_library(
    songs: dict, folders: dict[str, Path], warnings: list[str]
) -> list[Path]:
    """The songs `include`, `pick` and `exclude` choose."""
    for key in ("set", "spares"):
        if key in songs:
            raise BuildError(
                f"[songs] {key} is for set lists, but this book is a song library: "
                'add type = "set-list" under [book]'
            )
    include = songs.get("include", [])
    if include == "all":
        include = list(folders)
    include = _list(include, "include")
    for name in include:
        if name not in folders:
            raise BuildError(
                f'[songs] include names "{name}", but there\'s no [sources.{name}]: '
                "check the spelling"
            )
    picked = []
    for ref in _list(songs.get("pick", []), "pick"):
        song, missing = _song(ref, folders, "pick")
        if missing:
            raise BuildError(missing)
        picked.append(song)
    excluded = set()
    for ref in _list(songs.get("exclude", []), "exclude"):
        # A warning, not an error: a collection that tracks the latest may drop it.
        song, missing = _song(ref, folders, "exclude")
        if missing:
            warnings.append(missing)
        excluded.add(song)

    included = [p for name in include for p in song_files(folders[name])]
    chosen = list(dict.fromkeys(p for p in picked + included if p not in excluded))
    if not chosen:
        raise BuildError("no songs chosen: add include or pick under [songs]")
    return chosen


def _set_list(
    songs: dict, folders: dict[str, Path], warnings: list[str]
) -> tuple[list[Path], tuple[Section, ...]]:
    """The songs in running order, from [[songs.set]] or `pick`, then `spares`."""
    for key in ("include", "exclude"):
        if key in songs:
            raise BuildError(
                f"[songs] {key} isn't for set lists: choose songs with [[songs.set]] "
                "or pick"
            )
    sets = songs.get("set", [])
    if not isinstance(sets, list) or not all(isinstance(s, dict) for s in sets):
        raise BuildError("[songs] set: write each set as a [[songs.set]] table")
    if sets and "pick" in songs:
        raise BuildError("use [[songs.set]] or [songs] pick in a set list, not both")
    groups = []
    for n, table in enumerate(sets, 1):
        where = f"[[songs.set]] number {n}"
        warnings += _unknown(table, _SET_KEYS, where)
        name = _text(table, "name", where)
        if not name:
            raise BuildError(f'{where} needs a name: add name = "…"')
        refs = _list(table.get("songs", []), f'set "{name}" songs')
        if not refs:
            raise BuildError(
                f'set "{name}" has no songs: add songs = ["carols:Silent Night", …]'
            )
        time = _text(table, "running-time", where)
        notes = _text(table, "notes", where)
        groups.append((Section(name, len(refs), time, notes), refs, f'set "{name}"'))
    if picked := _list(songs.get("pick", []), "pick"):
        groups.append((Section("", len(picked)), picked, "pick"))
    if spares := _list(songs.get("spares", []), "spares"):
        groups.append((Section(SPARES, len(spares)), spares, "spares"))
    chosen: list[Path] = []
    for _, refs, key in groups:
        for ref in refs:
            song, missing = _song(ref, folders, key)
            if missing:
                raise BuildError(missing)
            if song in chosen:
                raise BuildError(
                    f'"{ref}" is in the set list twice: a song can be in only one '
                    "set, or in spares, so take one out"
                )
            chosen.append(song)
    if not chosen:
        raise BuildError("the set list has no songs: add [[songs.set]] tables")
    return chosen, tuple(section for section, _, _ in groups)


def _source(name: str, source: dict, base: Path) -> tuple[Path, str, list[str]]:
    """The songs folder for one source, its link for Credits (or ""), and warnings."""
    where = f"[sources.{name}]"
    warnings = _unknown(source, _SOURCE_KEYS, where)
    local, url = _text(source, "path", where), _text(source, "git", where)
    pin, link = _text(source, "pin", where), _text(source, "link", where)
    if bool(local) == bool(url):
        raise BuildError(
            f'{where} needs path = "…" for a folder on your computer, or git = "…" '
            "for a Git repository, but not both"
        )
    if pin and not url:
        raise BuildError(
            f"{where} has a pin, but only a git collection can have one: take the "
            'pin out, or use git = "…"'
        )
    if "link" in source and not link.startswith(("https://", "http://")):
        raise BuildError(
            f'{where} link "{link}" isn\'t a web address: use one starting https://'
        )
    if url:
        root, more = fetch(name, url, pin or None)
        warnings += more
    else:
        root = base / Path(local).expanduser()
        if not root.is_dir():
            raise BuildError(
                f"{where} path: there's no folder {root.resolve()}. A path is "
                "relative to the StrumBook file."
            )
    root = root.resolve()
    sub = _text(source, "folder", where)
    folder = (root / sub).resolve() if sub else root / "songs"
    if not sub and not folder.is_dir():
        folder = root
    if not folder.is_relative_to(root):
        raise BuildError(
            f'{where} folder "{sub}" is outside the collection: name a folder inside it'
        )
    if not song_files(folder):
        raise BuildError(
            f"no songs in {folder}/ ({where}); StrumBook reads files ending in .cho. "
            'If they\'re in a folder inside it, set folder = "…"'
        )
    return folder, link, warnings


def _image(book: dict, base: Path) -> Path | None:
    """The title page's image, beside the StrumBook file; render.py reads it."""
    name = _text(book, "image", "[book]")
    if not name:
        return None
    image = base / Path(name).expanduser()
    if not image.is_file():
        raise BuildError(
            f"[book] image: there's no file {image.resolve()}. A path is relative "
            "to the StrumBook file."
        )
    return image.resolve()


def _links(book: dict, warnings: list[str]) -> tuple[tuple[str, str], ...]:
    """The title page's links, as (label, address), each checked."""
    links = book.get("links", [])
    if not isinstance(links, list) or not all(isinstance(x, dict) for x in links):
        raise BuildError(
            '[book] links must be a list of { label = "…", url = "…" }, in square '
            "brackets"
        )
    result = []
    for n, link in enumerate(links, 1):
        warnings += _unknown(link, _LINK_KEYS, f"[book] links number {n}")
        label = _text(link, "label", f"[book] links number {n}")
        url = _text(link, "url", f"[book] links number {n}")
        if not label:
            raise BuildError(f'[book] link "{url or n}" needs a label: add label = "…"')
        if not url:
            raise BuildError(f'[book] link "{label}" needs an address: add url = "…"')
        if not url.startswith(("https://", "http://")):
            raise BuildError(
                f'[book] link "{label}": "{url}" isn\'t an http:// or https:// address'
            )
        result.append((label, url))
    return tuple(result)


def _song(ref: object, folders: dict[str, Path], key: str) -> tuple[Path | None, str]:
    """The song file `ref` names, matched exactly, or None and why not."""
    if not isinstance(ref, str) or ":" not in ref:
        raise BuildError(
            f'[songs] {key}: "{ref}" needs the collection\'s name, a colon and the '
            'song\'s file name without .cho, such as "carols:Silent Night"'
        )
    name, stem = ref.split(":", 1)
    if name not in folders:
        raise BuildError(
            f'[songs] {key}: "{ref}" names "{name}", but there\'s no '
            f"[sources.{name}]: check the spelling"
        )
    songs = {p.stem: p for p in song_files(folders[name])}
    if stem in songs:
        return songs[stem], ""
    near = [s for s in songs if s.casefold() == stem.casefold()]
    hint = f' (did you mean "{near[0]}"?)' if near else ""
    # An exclude that finds nothing is a warning: say what it means for the book.
    left = ", so nothing was left out" if key == "exclude" else ""
    return None, f"[songs] {key}: there's no {stem}.cho in [sources.{name}]{left}{hint}"


def _toml_error(name: str, text: str, error: tomllib.TOMLDecodeError) -> str:
    """What went wrong in a StrumBook file that isn't valid TOML, where, and how to
    write it, with help for the likeliest slips from ChordPro."""
    at = _AT.search(str(error))
    if at is None:  # not expected, but never hide what tomllib said
        return f"{name} isn't valid TOML: {error}"
    problem = str(error)[: at.start()]
    problem = f"this isn't valid TOML ({problem[:1].lower() + problem[1:]})"
    docs = f"see how to write a StrumBook file at {_DOCS}"
    if at[1] is None:
        return (
            f"{name}, at the end of the file: {problem}; look for a missing ] or "
            f"closing quotes, and {docs}"
        )
    number, column = int(at[1]), int(at[2])
    lines = text.split("\n")  # as tomllib counts them
    found = lines[number - 1].strip() if number <= len(lines) else ""
    if SIGN_IN.search(found):  # don't print it: it may hold a password or token
        return (
            f"{name}, line {number}: a git address can't hold sign-in details: take "
            "them out, and git will ask for them"
        )
    if advice := _slip_advice(found):
        return f"{name}, line {number}: {advice}"
    return f"{name}, line {number}, column {column}: {problem}; {docs}"


def _slip_advice(found: str) -> str | None:
    """How to write `found` in TOML, if it's one of the likeliest slips."""
    if match := _CHORDPRO.fullmatch(found):
        key, value = match.groups()
        under = " under [book]" if key in _BOOK_KEYS | _SETTINGS else ""
        return (
            f"{found!r} is how a ChordPro song writes it; in a StrumBook file, "
            f"write {_toml_form(key, value)}{under}"
        )
    if match := _COLON.fullmatch(found):
        return f"{found!r} needs an equals sign: write {_toml_form(*match.groups())}"
    if match := _UNQUOTED.fullmatch(found):
        key, value = match.groups()
        form = _toml_form(key, value)
        if form.endswith('"'):
            return f"{found!r} needs quotes around the text: write {form}"
        if form != f"{key} = {value.strip()}":
            return f"{found!r} needs true or false, not on or off: write {form}"
    return None  # a value TOML can read, so the slip is elsewhere: a repeated key


def _toml_form(key: str, value: str) -> str:
    """`key = value` in TOML: on and off for a setting become true and
    false, a value TOML can already read stays as written, and anything else is text
    in quotes."""
    value = value.strip()
    if key in _ON_OFF and value.lower() in ("on", "off"):
        return f"{key} = {str(value.lower() == 'on').lower()}"
    try:
        tomllib.loads(f"v = {value}")
    except tomllib.TOMLDecodeError:
        value = json.dumps(value, ensure_ascii=False)
    return f"{key} = {value}"


def _table(data: dict, key: str) -> dict:
    value = data.get(key, {})
    if not isinstance(value, dict):
        # Collections are tables of their own, so [sources] alone holds none.
        form = (
            "a [sources.NAME] table for each collection"
            if key == "sources"
            else f"[{key}] on a line of its own"
        )
        raise BuildError(f"{key} must be a table: write {form}")
    return value


def _text(table: dict, key: str, where: str) -> str:
    value = table.get(key, "")
    if not isinstance(value, str):
        raise BuildError(f'{where} {key} must be text in quotes: {key} = "…"')
    return value.strip()


def _list(value: object, key: str) -> list:
    if not isinstance(value, list):
        raise BuildError(f'[songs] {key} must be a list, in square brackets: ["…"]')
    return value


def _unknown(table: dict, known: set[str], where: str) -> list[str]:
    return [
        f"{where + ' ' if where else ''}{key} isn't a setting StrumBook knows, so it "
        "was ignored: check the spelling"
        for key in table
        if key not in known
    ]


def _either(options) -> str:
    """The options in quotes, as a list ending "or": "a", "b" or "c"."""
    *most, last = (f'"{o}"' for o in options)
    return f"{', '.join(most)} or {last}" if most else last
