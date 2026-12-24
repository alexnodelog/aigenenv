from textkit.counting import count_words


def test_counts_words_between_any_white_space() -> None:
    assert count_words("one  two\nthree") == 3


def test_empty_text_has_no_words() -> None:
    assert count_words("") == 0
