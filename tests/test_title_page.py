"""Issue #28: a prettier title page, with an image and links. Built from StrumBook files
on the fixture carols. The images are made here (public domain: plain colour blocks)."""

import struct
import zlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
from book_helpers import (
    ADDRESS,
    assert_clean_error,
    built,
    git_source,
    page_text,
    redirect,
    run,
    warning_lines,
    write_book,
)
from pdf_helpers import Run, run_with, runs_on
from pypdf import PdfReader
from pypdf.generic import ContentStream

SIDE = 16 / 25.4 * 72  # the side margin, 16mm, in points
RED = (200 / 255, 30 / 255, 30 / 255)  # the colour of every test picture

# Images: a 60 x 30 red PNG, a 32 x 16 JPEG, a 60 x 30 red SVG.


def _chunk(kind: bytes, body: bytes) -> bytes:
    return (
        struct.pack(">I", len(body))
        + kind
        + body
        + struct.pack(">I", zlib.crc32(kind + body))
    )


def png_bytes(width: int = 60, height: int = 30) -> bytes:
    rows = (b"\x00" + bytes([200, 30, 30]) * width) * height
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(rows))
        + _chunk(b"IEND", b"")
    )


def _segment(marker: int, body: bytes) -> bytes:
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body


def jpeg_bytes() -> bytes:
    """A baseline JPEG, 32 x 16 grey: every 8 x 8 block is a flat DC value of zero."""
    codes = bytes([1]) + bytes(15) + bytes([0])  # one code, "0", for symbol 0
    return (
        b"\xff\xd8"
        + _segment(0xDB, b"\x00" + bytes([1] * 64))
        + _segment(0xC0, struct.pack(">BHHB", 8, 16, 32, 1) + bytes([1, 0x11, 0]))
        + _segment(0xC4, b"\x00" + codes)
        + _segment(0xC4, b"\x10" + codes)
        + _segment(0xDA, bytes([1, 1, 0, 0, 63, 0]))
        + bytes(2)  # eight blocks of "0" (DC) and "0" (end of block)
        + b"\xff\xd9"
    )


def svg_text(width: int = 60, height: int = 30) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<rect width="{width}" height="{height}" fill="#c81e1e"/></svg>'
    )


def write_image(tmp_path: Path, name: str) -> Path:
    path = tmp_path / "books" / name
    path.parent.mkdir(exist_ok=True)
    if name.endswith(".png"):
        path.write_bytes(png_bytes())
    elif name.endswith(".jpg"):
        path.write_bytes(jpeg_bytes())
    else:
        path.write_text(svg_text(), encoding="utf-8")
    return path


# Finding things on the title page.


@dataclass(frozen=True)
class Box:
    left: float
    right: float
    top: float  # from the top of the page, in points
    bottom: float


def pictures(reader: PdfReader, page_number: int) -> list[Box]:
    """Where pictures are drawn: image or form XObjects, and anything filled in RED
    (an SVG may be drawn as shapes). Boxes are in points from the page's top left."""
    page = reader.pages[page_number]
    height = float(page.mediabox.height)
    xobjects = page["/Resources"].get("/XObject", {})
    stream = ContentStream(page.get_contents(), reader)
    ctm, saved = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), []
    fill: tuple[float, ...] = (0.0,)
    path: list[tuple[float, float]] = []
    found: list[Box] = []

    def at(m: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
        return (x * m[0] + y * m[2] + m[4], height - (x * m[1] + y * m[3] + m[5]))

    def box(points: list[tuple[float, float]]) -> Box:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        return Box(min(xs), max(xs), min(ys), max(ys))

    for operands, op in stream.operations:
        if op == b"q":
            saved.append((ctm, fill))
        elif op == b"Q":
            ctm, fill = saved.pop() if saved else (ctm, fill)
        elif op == b"cm":
            n = tuple(float(v) for v in operands)
            ctm = (
                n[0] * ctm[0] + n[1] * ctm[2],
                n[0] * ctm[1] + n[1] * ctm[3],
                n[2] * ctm[0] + n[3] * ctm[2],
                n[2] * ctm[1] + n[3] * ctm[3],
                n[4] * ctm[0] + n[5] * ctm[2] + ctm[4],
                n[4] * ctm[1] + n[5] * ctm[3] + ctm[5],
            )
        elif op in (b"rg", b"scn", b"sc"):
            fill = tuple(float(v) for v in operands if isinstance(v, int | float))
        elif op in (b"m", b"l"):
            path.append(at(ctm, float(operands[0]), float(operands[1])))
        elif op == b"re":
            x, y, w, h = (float(v) for v in operands)
            path += [at(ctm, x, y), at(ctm, x + w, y + h)]
        elif op in (b"f", b"f*") and path:
            if len(fill) == 3 and all(
                abs(a - b) < 0.01 for a, b in zip(fill, RED, strict=False)
            ):
                found.append(box(path))
            path = []
        elif op in (b"n", b"S", b"s"):
            path = []
        elif op == b"Do":
            kind = xobjects[operands[0]].get_object().get("/Subtype")
            if kind in ("/Image", "/Form"):
                found.append(box([at(ctm, 0, 0), at(ctm, 1, 1)]))
    return found


def picture(reader: PdfReader) -> Box:
    boxes = pictures(reader, 0)
    assert boxes, "no picture on the title page"
    return Box(
        min(b.left for b in boxes),
        max(b.right for b in boxes),
        min(b.top for b in boxes),
        max(b.bottom for b in boxes),
    )


def page_size(reader: PdfReader) -> tuple[float, float]:
    box = reader.pages[0].mediabox
    return float(box.width), float(box.height)


def web_links(reader: PdfReader) -> list[tuple[str, tuple[float, ...]]]:
    """(address, rect) of each web link on the title page; rect is x0, y0, x1, y1 from
    the page's bottom left."""
    found = []
    for ref in reader.pages[0].get("/Annots", []):
        annot = ref.get_object()
        action = annot.get("/A")
        if action is not None and "/URI" in action.get_object():
            rect = tuple(float(v) for v in annot["/Rect"])
            found.append((str(action.get_object()["/URI"]), rect))
    return found


def build(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    book: str = "",
    **options: str,
) -> PdfReader:
    return built(
        write_book(tmp_path, book=book, **options),
        tmp_path / "book.pdf",
        capsys=capsys,
    )


def title_page(reader: PdfReader) -> str:
    return page_text(reader, range(1))


# The image.


@pytest.mark.parametrize("name", ["picture.png", "picture.jpg", "picture.svg"])
def test_an_image_is_shown_under_the_title_within_the_text_width(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    write_image(tmp_path, name)
    reader = build(tmp_path, capsys, f'image = "{name}"')
    width, height = page_size(reader)
    image = picture(reader)
    title = run_with(reader, 0, "Test Book")
    assert image.top > title.top  # under the title
    assert image.left >= SIDE - 1
    assert image.right <= width - SIDE + 1
    assert image.bottom - image.top <= 0.43 * height
    assert image.right - image.left > 0.5 * width  # scaled up to fit, not left tiny


def test_a_tall_image_is_kept_to_about_42_percent_of_the_page_height(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "tall.png").write_bytes(png_bytes(30, 120))
    reader = build(tmp_path, capsys, 'image = "tall.png"')
    width, height = page_size(reader)
    image = picture(reader)
    assert 0.2 * height < image.bottom - image.top <= 0.43 * height
    assert image.left >= SIDE - 1
    assert image.right <= width - SIDE + 1


def test_without_an_image_the_title_page_has_no_picture(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys)
    assert pictures(reader, 0) == []


def test_the_image_is_found_beside_the_strumbook_file_not_the_working_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_image(tmp_path, "picture.png")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    reader = build(tmp_path, capsys, 'image = "picture.png"')
    assert picture(reader)


def test_a_missing_image_is_an_error_naming_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, book='image = "nowhere.png"')
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "nowhere.png")


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("words.png", b"These are words, not a PNG."),
        ("cut-short.png", png_bytes()[:30]),
        ("cut-short.jpg", jpeg_bytes()[:30]),
        ("empty.svg", b""),
        ("not-xml.svg", b"This is not an SVG."),
        ("picture.gif", b"GIF89a\x01\x00\x01\x00\x00\x00\x00;"),
        ("notes.txt", b"Just some notes."),
    ],
)
def test_an_unreadable_image_is_an_error_naming_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, content: bytes
) -> None:
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / name).write_bytes(content)
    book = write_book(tmp_path, book=f'image = "{name}"')
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, name)


def test_an_image_that_is_not_a_string_is_an_error_naming_the_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, book="image = 42")
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "image")


# The links.

LINKS = (
    'links = [\n  { label = "Get the book", url = "https://example.org/songbook.pdf" },\n'
    '  { label = "Join us", url = "http://example.org/join" },\n]'
)
ADDRESSES = ["https://example.org/songbook.pdf", "http://example.org/join"]


def test_each_link_is_printed_with_its_label_and_goes_to_its_address(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys, LINKS)
    text = title_page(reader)
    assert "Get the book" in text
    assert "Join us" in text
    assert text.index("Get the book") < text.index("Join us")  # in the order given
    _, height = page_size(reader)
    found = dict(web_links(reader))
    assert set(found) == set(ADDRESSES)
    for label, address in zip(["Get the book", "Join us"], ADDRESSES, strict=True):
        words = run_with(reader, 0, label)
        x0, y0, x1, y1 = found[address]
        assert x0 - 1 <= words.x <= x1  # the label itself is the tappable part
        assert y0 - 3 <= height - words.top <= y1 + 3


def test_the_links_sit_in_a_row_along_the_foot_centred(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys, LINKS)
    width, height = page_size(reader)
    rects = [rect for _, rect in web_links(reader)]
    assert len(rects) == 2
    assert all(rect[3] < 0.25 * height for rect in rects)  # along the foot
    assert abs(rects[0][1] - rects[1][1]) < 3  # one row
    left, right = min(r[0] for r in rects), max(r[2] for r in rects)
    assert abs((left + right) / 2 - width / 2) < 6


def test_a_book_with_no_links_has_no_web_links_on_the_title_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert web_links(build(tmp_path, capsys)) == []


@pytest.mark.parametrize(
    "link",
    [
        '{ label = "Files", url = "ftp://example.org/book.pdf" }',
        '{ label = "Run me", url = "javascript:alert(1)" }',
        '{ label = "Write to us", url = "mailto:band@example.org" }',
        '{ label = "Local", url = "file:///etc/hosts" }',
        '{ label = "Plain", url = "example.org/book.pdf" }',
    ],
)
def test_a_link_that_is_not_http_or_https_is_an_error_naming_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], link: str
) -> None:
    good = '{ label = "Fine", url = "https://example.org/" }'
    book = write_book(tmp_path, book=f"links = [{good}, {link}]")
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out)
    label, url = link.split('"')[1], link.split('"')[3]
    assert label in err or url in err
    assert "Fine" not in err  # it names the bad link, not the good one


@pytest.mark.parametrize(
    "link",
    [
        '{ url = "https://example.org/nameless" }',
        '{ label = "", url = "https://example.org/nameless" }',
    ],
)
def test_a_link_with_no_label_is_an_error_naming_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], link: str
) -> None:
    book = write_book(tmp_path, book=f"links = [{link}]")
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "https://example.org/nameless")


def test_a_link_with_no_address_is_an_error_naming_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(tmp_path, book='links = [{ label = "Goes nowhere" }]')
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "Goes nowhere")


@pytest.mark.parametrize(
    "links",
    [
        'links = "https://example.org/"',
        'links = ["https://example.org/"]',
        "links = 7",
        'links = { label = "One", url = "https://example.org/" }',
    ],
)
def test_links_that_are_not_a_list_of_tables_is_an_error_naming_the_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], links: str
) -> None:
    book = write_book(tmp_path, book=links)
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "links")


# The edition line and the tuning line.


def edition_line(reader: PdfReader, start: str) -> Run:
    return run_with(reader, 0, start)


def test_the_default_edition_reads_last_updated_with_todays_date_and_song_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys)
    today = date.today()  # this can flake only if the build runs over midnight
    assert f"Last updated {today.day} {today:%B %Y} · 5 songs" in title_page(reader)


def test_a_named_edition_is_printed_as_given_with_the_song_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys, 'edition = "4th edition, January 2020"')
    text = title_page(reader)
    assert "4th edition, January 2020 · 5 songs" in text
    assert "Last updated" not in text


def test_the_tuning_line_follows_just_under_the_edition_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys, 'edition = "4th edition, January 2020"')
    assert "4th edition, January 2020 · 5 songs Chord shapes:" in title_page(reader)
    edition = edition_line(reader, "4th edition")
    tuning = edition_line(reader, "Chord shapes:")
    assert tuning.top > edition.top
    assert tuning.top - edition.top < 30  # just under: the next line, not a page away
    assert tuning.size < edition.size  # small


# Nothing left of the old label and footer.


def test_a_song_library_title_page_has_no_label_and_no_made_with_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = title_page(build(tmp_path, capsys))
    assert "Test Book" in text
    for old in ["SONGBOOK", "SET LIST", "Made with StrumBook", "Made with"]:
        assert old not in text


def test_a_set_list_title_page_has_no_label_and_no_made_with_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    songs = '[[songs.set]]\nname = "Set 1"\nsongs = ["carols:Away In A Manger"]'
    reader = build(tmp_path, capsys, 'type = "set-list"', songs=songs)
    text = title_page(reader)
    assert "Test Book" in text
    for old in ["SONGBOOK", "SET LIST", "Made with StrumBook", "Made with"]:
        assert old not in text


# The whole page: order and centring.


def test_everything_is_in_order_top_to_bottom(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_image(tmp_path, "picture.png")
    book = (
        'subtitle = "Songs for a winter evening"\nimage = "picture.png"\n'
        'edition = "4th edition, January 2020"\nnotes = "Bring mince pies."\n' + LINKS
    )
    reader = build(tmp_path, capsys, book)
    image = picture(reader)
    tops = [
        run_with(reader, 0, "Test Book").top,
        run_with(reader, 0, "Songs for a winter").top,
        image.top,
        image.bottom,
        run_with(reader, 0, "4th edition").top,
        run_with(reader, 0, "Chord shapes:").top,
        run_with(reader, 0, "Bring mince pies.").top,
        run_with(reader, 0, "Get the book").top,
    ]
    assert tops == sorted(tops)
    assert len(set(tops)) == len(tops)
    text = title_page(reader)
    positions = [
        text.index(s)
        for s in [
            "Test Book",
            "Songs for a winter",
            "4th edition",
            "Chord shapes:",
            "Bring mince pies.",
            "Get the book",
        ]
    ]
    assert positions == sorted(positions)


def test_the_title_and_subtitle_are_centred_not_left_aligned(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reader = build(tmp_path, capsys, 'subtitle = "Songs for a winter evening"')
    width, _ = page_size(reader)
    for start in ["Test Book", "Songs for a winter"]:
        line = run_with(reader, 0, start)
        # A centred line starts as far in from the left as it ends from the right, so
        # its width is the page width less twice its start. These lines are short, well
        # under the text width, so they must start well in from the margin.
        shown = width - 2 * line.x
        assert 0.1 * width < shown < 0.8 * width, start
    # The title is a short word pair, so the same reasoning pins its centre closely.
    title = run_with(reader, 0, "Test Book")
    assert 36 * 2 < width - 2 * title.x < 36 * 7  # about 2 to 7 em wide at 36pt


def test_the_title_is_about_36pt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    title = run_with(build(tmp_path, capsys), 0, "Test Book")
    assert 33 <= title.size <= 39


@pytest.mark.parametrize(
    ("title", "lines"),
    [("The Cambridge Ukulele Songbook", 2), ("Christmas Carols", 1)],
)
def test_a_long_title_breaks_over_two_lines_and_a_short_one_stays_on_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], title: str, lines: int
) -> None:
    reader = build(tmp_path, capsys, title=title)
    shown = [r for r in runs_on(reader, 0) if r.size > 28]
    assert " ".join(r.text for r in shown).split() == title.split()
    assert len(shown) == lines
    if lines == 2:  # balanced: neither line is much shorter than the other
        a, b = (len(r.text) for r in shown)
        assert min(a, b) / max(a, b) >= 0.6


# Links that wrap, pictures that point elsewhere, and what a title page of "off" needs.

WRAPPING = [
    ("Where to get this book", "https://example.org/get"),
    ("Join our mailing list", "https://example.org/list"),
    ("Our website", "https://example.org/"),
    ("Wednesday sessions at the Six Bells", "https://example.org/sessions"),
    ("Facebook group", "https://example.org/group"),
    ("Chord charts for beginners", "https://example.org/charts"),
]


def test_links_that_wrap_onto_a_second_row_are_each_centred(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    table = ",\n".join(f'  {{ label = "{a}", url = "{b}" }}' for a, b in WRAPPING)
    reader = build(tmp_path, capsys, f"links = [\n{table},\n]")
    width, _ = page_size(reader)
    rects = [rect for _, rect in web_links(reader)]
    assert len(rects) == len(WRAPPING)
    rows: list[list[tuple[float, ...]]] = []
    for rect in sorted(rects, key=lambda r: -r[1]):  # top row first
        if rows and abs(rows[-1][0][1] - rect[1]) < 3:
            rows[-1].append(rect)
        else:
            rows.append([rect])
    assert len(rows) >= 2, "the links did not wrap"
    for row in rows:
        centre = (min(r[0] for r in row) + max(r[2] for r in row)) / 2
        assert abs(centre - width / 2) < 3, row


def page_images(reader: PdfReader) -> list[tuple[int, int]]:
    """(width, height) of every image anywhere on the title page, inside forms too."""
    found: list[tuple[int, int]] = []

    def walk(resources: object, seen: set[int]) -> None:
        xobjects = resources.get("/XObject", {}) if resources else {}  # type: ignore[attr-defined]
        for ref in xobjects.values():
            obj = ref.get_object()
            if id(obj) in seen:
                continue
            seen.add(id(obj))
            if obj.get("/Subtype") == "/Image":
                found.append((int(obj["/Width"]), int(obj["/Height"])))
            elif "/Resources" in obj:
                walk(obj["/Resources"], seen)

    walk(reader.pages[0].get("/Resources"), set())
    return found


@pytest.mark.parametrize("form", ["path", "file-url", "xlink-path"])
def test_an_svg_linking_to_another_file_does_not_pull_it_into_the_book(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], form: str
) -> None:
    secret = tmp_path / "elsewhere" / "other.png"
    secret.parent.mkdir()
    secret.write_bytes(png_bytes(7, 5))  # 7 x 5: no other picture here is this size
    where = secret.as_uri() if form == "file-url" else str(secret)
    attribute = "xlink:href" if form == "xlink-path" else "href"
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "linker.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" width="60" height="30">'
        f'<image {attribute}="{where}" width="60" height="30"/></svg>',
        encoding="utf-8",
    )
    book = write_book(tmp_path, book='image = "linker.svg"')
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    if code != 0:
        assert_clean_error(code, err, out, "linker.svg")
    else:
        assert (7, 5) not in page_images(PdfReader(out))


@pytest.mark.parametrize(
    "text",
    [
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '<svg xmlns="http://www.w3.org/2000/svg" width="60"><rect></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="60" height="30"><g>',
    ],
)
def test_an_svg_that_cannot_be_parsed_is_an_error_naming_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "broken.svg").write_text(text, encoding="utf-8")
    book = write_book(tmp_path, book='image = "broken.svg"')
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "broken.svg")


def test_with_the_title_page_off_in_the_file_the_image_is_not_needed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "words.png").write_bytes(b"These are words, not a PNG.")
    book = write_book(tmp_path, book='image = "words.png"', build="title-page = false")
    reader = built(book, tmp_path / "book.pdf", capsys=capsys)
    assert "Test Book" not in title_page(reader)


def test_with_the_title_page_off_on_the_command_line_the_image_is_not_needed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "words.png").write_bytes(b"These are words, not a PNG.")
    book = write_book(tmp_path, book='image = "words.png"')
    reader = built(book, tmp_path / "book.pdf", "--title-page", "off", capsys=capsys)
    assert "Test Book" not in title_page(reader)


def test_an_unknown_key_in_a_link_warns_naming_it_and_the_link_still_builds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book = write_book(
        tmp_path,
        book='links = [{ label = "Site", url = "https://example.org", qr = true }]',
    )
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert code == 0, err
    warnings = warning_lines(err)
    assert len(warnings) == 1, err
    assert "qr" in warnings[0]
    reader = PdfReader(out)
    assert "Site" in title_page(reader)
    assert [a for a, _ in web_links(reader)] == ["https://example.org"]


@pytest.mark.usefixtures("isolated_home")
def test_a_bad_link_is_reported_before_any_git_source_is_fetched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    redirect(monkeypatch, {ADDRESS: tmp_path / "nowhere.git"})
    book = write_book(
        tmp_path,
        sources=git_source(),
        book='links = [{ label = "Odd one", url = "ftp://example.org/x" }]',
    )
    out = tmp_path / "book.pdf"
    code, err = run(book, out, capsys=capsys)
    assert_clean_error(code, err, out, "Odd one")
    assert "carols" not in err
