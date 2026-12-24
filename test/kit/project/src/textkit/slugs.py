"""URL slugs."""

import re


def slugify(title: str) -> str:
    """Return the title as a lower-case slug joined by hyphens."""
    words = re.findall(r"\w+", title.lower())
    return "-".join(words)
