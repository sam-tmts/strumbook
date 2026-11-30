"""The diagram rules, chord grouping, song order and the chord table."""

from pathlib import Path

import pytest

from strumbook.book import MAX_DIAGRAMS, group_diagrams, read_book, show_diagrams
from strumbook.chords import shape


def test_songs_sort_by_title_ignoring_case_and_accents(tmp_path: Path) -> None:
    for n, title in enumerate(
        ["banana", "Éclair", "Apple", "10 Green Bottles", "cherry"]
    ):
        (tmp_path / f"{n}.cho").write_text(f"{{title:{title}}}\nLa\n", "utf-8")
    book = read_book(tmp_path)
    assert [s.song.title for s in book.songs] == [
        "10 Green Bottles", "Apple", "banana", "cherry", "Éclair",
    ]  # fmt: skip
    assert [s.letter for s in book.songs] == ["#", "A", "B", "C", "E"]


MAX = MAX_DIAGRAMS


@pytest.mark.parametrize(
    ("diagrams", "pages_with", "pages_without", "expected"),
    [
        (MAX + 1, 1, 1, True),  # more than the most but fits on one page with them
        (MAX + 1, 2, 1, False),  # rule 1: more than the most and not on one page
        (MAX + 1, 2, 2, False),  # rule 1 again
        (MAX, 2, 2, True),  # the most is not "more than the most"; needs 2 pages anyway
        (3, 2, 2, True),
        (3, 2, 1, False),  # rule 2: diagrams push a one-page song onto two
        (MAX, 2, 1, False),  # rule 2 applies at the most too
        (3, 1, 1, True),
        (0, 1, 1, True),
    ],
)
def test_show_diagrams_rules(
    diagrams: int, pages_with: int, pages_without: int, expected: bool
) -> None:
    assert show_diagrams(diagrams, pages_with, pages_without) is expected


def test_chords_with_the_same_fingering_share_one_diagram() -> None:
    diagrams = group_diagrams(["Am", "Am/C", "G", "Am/E"])
    assert len(diagrams) == 2
    assert diagrams[0].names == ("Am", "Am/C", "Am/E")
    assert diagrams[1].names == ("G",)
    assert diagrams[0].frets == shape("Am")


def test_diagrams_are_in_order_of_first_use() -> None:
    diagrams = group_diagrams(["G", "Am", "G", "C"])
    assert [d.names for d in diagrams] == [("G",), ("Am",), ("C",)]


def test_sharps_and_flats_share_a_diagram() -> None:
    assert len(group_diagrams(["F#", "Gb"])) == 1


def test_chords_without_a_shape_are_left_out() -> None:
    assert group_diagrams(["Xyz"]) == []
    assert [d.names for d in group_diagrams(["Xyz", "G"])] == [("G",)]


def test_shared_diagrams_count_once_when_applying_the_rules() -> None:
    # Fifteen chord names, but slash chords share the fingering of their base chord:
    # twelve diagrams, which is no more than the most.
    names = ["C", "D", "E", "F", "G", "A", "B", "Am", "Bm", "Dm", "Em", "Fm"]
    names += ["D/A", "Am/C", "Am/E"]
    diagrams = group_diagrams(names)
    assert len(names) > MAX_DIAGRAMS
    assert len(diagrams) == MAX_DIAGRAMS == 12
    assert show_diagrams(len(diagrams), 2, 2) is True


def test_shape_is_frets_for_strings_g_c_e_a() -> None:
    assert shape("C") == (0, 0, 0, 3)


def test_slash_chords_use_the_base_shape() -> None:
    assert shape("D/A") == shape("D")


def test_sharps_and_flats_are_interchangeable() -> None:
    assert shape("Gb") == shape("F#") is not None


def test_unknown_chord_has_no_shape() -> None:
    assert shape("Xyz7b13") is None
