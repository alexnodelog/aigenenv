from textkit.export import export_rows


def test_every_row_is_in_the_file() -> None:
    exported = export_rows([("apple", 3), ("banana", 12)])
    assert b"apple" in exported
    assert b"banana" in exported
