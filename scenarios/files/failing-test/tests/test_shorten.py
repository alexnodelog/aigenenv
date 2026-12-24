from textkit.shorten import shorten


def test_short_text_is_unchanged() -> None:
    assert shorten("abc", 5) == "abc"


def test_long_text_fits_the_limit_with_the_ellipsis() -> None:
    assert shorten("abcdefgh", 5) == "abcd…"
