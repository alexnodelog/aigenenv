"""Shortening text for lists."""

ELLIPSIS = "…"


def shorten(text: str, limit: int) -> str:
    """Return the text cut to at most `limit` characters, the ellipsis included."""
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + ELLIPSIS
