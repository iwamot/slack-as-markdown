"""The shapes Slack writes a message in, and what each of them shows."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from itertools import product
from typing import TypeVar

T = TypeVar("T")


def sequences(items: Sequence[T], max_length: int) -> Iterator[tuple[T, ...]]:
    """Every sequence of items up to max_length long, empty first."""
    for length in range(max_length + 1):
        yield from product(items, repeat=length)


def lines(parts: Iterable[str]) -> str:
    """The parts that say something, each on a line of its own."""
    return "\n".join(filter(None, parts))


def paragraphs(parts: Iterable[str]) -> str:
    """The parts that say something, with a blank line between them."""
    return "\n\n".join(filter(None, parts))


def run(text: str, **styles: bool) -> dict:
    return {"type": "text", "text": text} | ({"style": styles} if styles else {})


def section(*elements: object) -> dict:
    return {"type": "rich_text_section", "elements": list(elements)}


def rich(*elements: object) -> dict:
    return {"type": "rich_text", "elements": list(elements)}


def plain(text: str) -> dict:
    return {"type": "plain_text", "text": text}


def mrkdwn(text: str) -> dict:
    return {"type": "mrkdwn", "text": text}


# Text objects, and what each reads as. A plain one is read as it stands.
TEXT_OBJECTS: list[tuple[object, str]] = [
    (plain("a *b* c"), "a *b* c"),
    (mrkdwn("*Build* _failed_"), "**Build** *failed*"),
    (mrkdwn("<https://example.com|the docs>"), "[the docs](https://example.com)"),
    (mrkdwn("*Branch*\nmain"), "**Branch**\nmain"),
    (mrkdwn("2 &lt; 3"), "2 < 3"),
]
# Text objects that say nothing.
SILENT: list[tuple[object, str]] = [
    (None, ""),
    ({}, ""),
    ("not a text object", ""),
    ({"type": "mrkdwn"}, ""),
    (mrkdwn(""), ""),
    (plain(""), ""),
]
TEXTS = [*TEXT_OBJECTS, *SILENT]
# One of each kind, where texts are combined with much else.
FEW_TEXTS = [TEXT_OBJECTS[0], TEXT_OBJECTS[1], SILENT[0], SILENT[4]]

# What a heading says of its level, and the level it is written at.
HEADING_LEVELS: list[tuple[object, int]] = [
    *((level, level) for level in range(1, 7)),
    *((level, 1) for level in (None, 0, -1, 7, 9, "2")),
]


def holding(**values: object) -> dict:
    """The values that are given; one that is None is left out."""
    return {key: value for key, value in values.items() if value is not None}
