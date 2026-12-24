"""Word counting."""


def count_words(text: str) -> int:
    """Return the number of words separated by white space."""
    return len(text.split())
