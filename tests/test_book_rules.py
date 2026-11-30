"""The diagram rules, chord grouping, song order and the chord table."""

from pathlib import Path

from strumbook.book import MAX_DIAGRAMS, choose_fit, group_diagrams, read_book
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
    assert choose_fit(len(diagrams), {(0, True): 2, (0, False): 2}) == (0, True)


def test_shape_is_frets_for_strings_g_c_e_a() -> None:
    assert shape("C") == (0, 0, 0, 3)


def test_slash_chords_use_the_base_shape() -> None:
    assert shape("D/A") == shape("D")


def test_sharps_and_flats_are_interchangeable() -> None:
    assert shape("Gb") == shape("F#") is not None


def test_unknown_chord_has_no_shape() -> None:
    assert shape("Xyz7b13") is None
