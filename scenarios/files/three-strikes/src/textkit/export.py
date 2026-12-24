"""Export for the partner system."""


def export_rows(rows: list[tuple[str, int]]) -> bytes:
    """Return the rows as the partner system's import file."""
    lines = [f"{name},{count}" for name, count in rows]
    return "\n".join(lines).encode("utf-8")
