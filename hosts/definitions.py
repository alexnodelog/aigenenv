"""Turns agents/<name>.md into the format of one coding agent. The body is never changed."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

TIERS = ("light", "standard", "deep")
ROLE_TIERS = {"planner": ("deep",), "builder": TIERS, "reviewer": ("standard", "deep")}


@dataclass(frozen=True)
class Definition:
    name: str
    description: str
    tools: frozenset[str]
    body: str
    model: str = ""


def read_definition(file: Path) -> Definition:
    _, head, body = file.read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
    return Definition(fields["name"], fields["description"], frozenset(fields["tools"].split(", ")), body.lstrip("\n"))


def read_tiers(text: str) -> dict[str, str]:
    """The lines `<tier>: <model>` of a model tier table. A tier without a line runs on the session's model."""
    return dict(re.findall(rf"^({'|'.join(TIERS)}): (\S+)$", text, flags=re.MULTILINE))


def per_tier(definition: Definition, tiers: dict[str, str]) -> list[Definition]:
    """For a coding agent that takes the model from the file: one more definition per tier that has a model."""
    return [
        Definition(f"{definition.name}-{tier}", definition.description, definition.tools, definition.body, tiers[tier])
        for tier in ROLE_TIERS[definition.name]
        if tier in tiers
    ]


def frontmatter(fields: dict[str, object], body: str) -> str:
    lines = [f"{name}: {value if isinstance(value, str) else json.dumps(value)}" for name, value in fields.items()]
    return "\n".join(["---", *lines, "---", "", body])
