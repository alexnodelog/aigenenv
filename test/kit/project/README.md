# textkit

Small text helpers: word counting and URL slugs.

## Setup

Needs `uv` and Python 3.12 or newer.

    uv sync

## Use

    from textkit.counting import count_words
    count_words("one two")

## Test

    uv run pytest
