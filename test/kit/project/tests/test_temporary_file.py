from pathlib import Path

from textkit.counting import count_words


def test_counts_words_of_a_file_in_a_temporary_folder(tmp_path: Path) -> None:
    file = tmp_path / "note.txt"
    file.write_text("one two", encoding="utf-8")
    assert count_words(file.read_text(encoding="utf-8")) == 2
