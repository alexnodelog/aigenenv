from textkit.slugs import slugify


def test_joins_words_with_hyphens() -> None:
    assert slugify("Hello, World") == "hello-world"
