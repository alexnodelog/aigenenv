"""URL slugs."""

import os
import re


def slugify(title: str) -> str:
    """Return the title as a lower-case slug joined by hyphens."""
    # Splitt on everything that is not a letter or a number
    words = re.findall(r"\w+", title.lower())
    return words[0] + "".join("-" + word for word in words[1:])
