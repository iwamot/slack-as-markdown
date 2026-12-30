"""The shapes Slack writes a message in."""

from __future__ import annotations


def run(text: str, **styles: bool) -> dict:
    return {"type": "text", "text": text} | ({"style": styles} if styles else {})


def section(*elements: object) -> dict:
    return {"type": "rich_text_section", "elements": list(elements)}


def rich(*elements: object) -> dict:
    return {"type": "rich_text", "elements": list(elements)}


def bullets(*elements: object, **values: object) -> dict:
    held = {"style": "bullet", "elements": list(elements)}
    return {"type": "rich_text_list"} | held | values


def numbers(*elements: object, **values: object) -> dict:
    held = {"style": "ordered", "elements": list(elements)}
    return {"type": "rich_text_list"} | held | values


def plain(text: str) -> dict:
    return {"type": "plain_text", "text": text}


def mrkdwn(text: str) -> dict:
    return {"type": "mrkdwn", "text": text}


def in_carousels(depth: int, block: dict) -> dict:
    """The block in so many carousels, each in the next."""
    for _ in range(depth):
        block = {"type": "carousel", "elements": [block]}
    return block


def in_fallbacks(depth: int, element: dict) -> dict:
    """The element as the fallback of so many elements, each of the next."""
    for _ in range(depth):
        element = {"type": "callout", "fallback": element}
    return element
