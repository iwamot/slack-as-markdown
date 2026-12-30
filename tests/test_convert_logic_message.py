from __future__ import annotations

import pytest
from shapes import rich, run, section

from slack_as_markdown._convert_logic import (
    _attachment_blocks,
    _attachment_fields_markdown,
    _attachment_image_markdown,
    _attachment_markdown,
    _attachment_string,
    _holds_link,
    _linked,
    _shared_from,
    attachments_as_markdown,
    message_as_markdown,
)

LINK = "https://example.com/1"
OTHER = "https://example.com/2"
DIVIDER = {"type": "divider"}
SAID = rich(section(run("ship it", bold=True)))


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        # The text sums the blocks up, and is read where they say nothing.
        ({"text": "summary", "blocks": [SAID]}, "**ship it**"),
        ({"text": "*bold*\n", "blocks": [rich()]}, "**bold**"),
        ({"text": "_太字_", "blocks": []}, "*太字*"),
        ({"text": f"<{LINK}|link>"}, f"[link]({LINK})"),
        # The attachments are drawn under what the message says.
        (
            {"text": "a", "attachments": [{"text": "*b*"}, {"title": "c"}]},
            "a\n\n**b**\n\nc",
        ),
        ({"blocks": [SAID], "attachments": [{"text": "b"}]}, "**ship it**\n\nb"),
        ({"text": "", "attachments": [{"text": "b"}]}, "b"),
        # What the files hold is for the caller to fetch.
        ({"text": "a", "files": [{"id": "F0123456", "name": "a.png"}]}, "a"),
        ({"text": 1, "blocks": "x", "attachments": "x"}, ""),
        ({}, ""),
        ("text", ""),
        ([], ""),
        (None, ""),
    ],
)
def test_message_as_markdown(message: object, expected: str):
    assert message_as_markdown(message) == expected


@pytest.mark.parametrize(
    ("attachments", "expected"),
    [
        (
            [{"text": "*first*"}, {"color": "28a745"}, "x", {"fallback": "second"}],
            "**first**\n\nsecond",
        ),
        ([{"title": ""}, {}], ""),
        ([], ""),
        ({}, ""),
        ("x", ""),
        (None, ""),
    ],
)
def test_attachments_as_markdown(attachments: object, expected: str):
    assert attachments_as_markdown(attachments) == expected


@pytest.mark.parametrize(
    ("attachment", "expected"),
    [
        # The parts in the order Slack draws them. The fallback is for clients
        # that show none of them.
        (
            {
                "color": "28a745",
                "mrkdwn_in": ["text"],
                "fallback": "Build failed",
                "actions": [{"type": "button", "text": "Re-run"}],
                "footer": "iwamot/actions",
                "image_url": LINK,
                "fields": [{"title": "*Status*", "value": "Success", "short": True}],
                "text": "It *passed*.",
                "title": "Validate",
                "title_link": LINK,
                "author_name": "x",
                "author_link": OTHER,
                "pretext": "by <https://example.com|x[bot]>",
            },
            (
                "by [x[bot]](https://example.com)\n\n"
                f"[x]({OTHER})\n\n[Validate]({LINK})\n\n"
                "It **passed**.\n\n**Status**\nSuccess\n\n"
                f"[image: {LINK}]\n\niwamot/actions\n\n[buttons: Re-run]"
            ),
        ),
        ({"color": "28a745", "fallback": "Build *failed*"}, "Build **failed**"),
        # Blocks come before the text and the fields that sum them up.
        (
            {
                "author_name": "someone",
                "blocks": [SAID],
                "text": "summary",
                "fields": [{"title": "t", "value": "v"}],
                "footer": "app",
            },
            "someone\n\n**ship it**\n\napp",
        ),
        (
            {"message_blocks": [{"message": {"blocks": [SAID]}}], "text": "summary"},
            "**ship it**",
        ),
        ({"blocks": [rich()], "text": "summary"}, "summary"),
        # Slack writes the footer of a shared message, in the reader's
        # language; the link back stands in for it.
        (
            {
                "is_msg_unfurl": True,
                "text": "said",
                "footer": "Slack Conversation",
                "from_url": LINK,
            },
            f"said\n\n{LINK}",
        ),
        ({"is_msg_unfurl": True, "text": "said", "footer": "Slack"}, "said"),
        ({"text": "said", "footer": "app", "from_url": LINK}, "said\n\napp"),
        (
            {"is_msg_unfurl": "true", "footer": "app", "from_url": LINK},
            "app",
        ),
        ({}, ""),
    ],
)
def test_attachment_markdown(attachment: dict, expected: str):
    assert _attachment_markdown(attachment) == expected


@pytest.mark.parametrize(
    ("attachment", "expected"),
    [
        ({"blocks": [DIVIDER]}, [DIVIDER]),
        (
            {"blocks": [DIVIDER], "message_blocks": [{"message": {"blocks": [SAID]}}]},
            [DIVIDER],
        ),
        # Each entry wraps one message.
        (
            {
                "blocks": [],
                "message_blocks": [
                    {"team": "T0123456", "message": {"blocks": [SAID, DIVIDER]}},
                    {"message": {"blocks": []}},
                    {"message": {"blocks": "x"}},
                    {"message": "x"},
                    {},
                    "x",
                    {"message": {"blocks": [DIVIDER]}},
                ],
            },
            [SAID, DIVIDER, DIVIDER],
        ),
        ({"blocks": "x", "message_blocks": "x"}, []),
        ({}, []),
    ],
)
def test_attachment_blocks(attachment: dict, expected: list):
    assert _attachment_blocks(attachment) == expected


@pytest.mark.parametrize(
    ("attachment", "expected"),
    [
        ({"from_url": LINK}, LINK),
        ({"from_url": ""}, ""),
        ({"from_url": 1}, ""),
        ({}, ""),
    ],
)
def test_shared_from(attachment: dict, expected: str):
    assert _shared_from(attachment) == expected


@pytest.mark.parametrize(
    ("attachment", "expected"),
    [
        ({"image_url": LINK, "thumb_url": OTHER}, f"[image: {LINK}]"),
        ({"image_url": "", "thumb_url": OTHER}, f"[image: {OTHER}]"),
        ({"thumb_url": OTHER}, f"[image: {OTHER}]"),
        ({"image_url": 1}, ""),
        ({}, ""),
    ],
)
def test_attachment_image_markdown(attachment: dict, expected: str):
    assert _attachment_image_markdown(attachment) == expected


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (
            [
                {"title": "*Status*", "value": ":tada: Success", "short": True},
                {"title": "", "value": ""},
                "x",
                {"title": "Took"},
                {"value": f"<{LINK}|23s>"},
            ],
            f"**Status**\n:tada: Success\n\nTook\n\n[23s]({LINK})",
        ),
        ([], ""),
        ("x", ""),
        (None, ""),
    ],
)
def test_attachment_fields_markdown(fields: object, expected: str):
    assert _attachment_fields_markdown(fields) == expected


@pytest.mark.parametrize(
    ("attachment", "key", "expected"),
    [
        ({"text": "*a* 2 &lt; 3", "title": "b"}, "text", "**a** 2 < 3"),
        ({"text": ""}, "text", ""),
        ({"text": 1}, "text", ""),
        ({"title": "b"}, "text", ""),
    ],
)
def test_attachment_string(attachment: dict, key: str, expected: str):
    assert _attachment_string(attachment, key) == expected


@pytest.mark.parametrize(
    ("attachment", "text_key", "url_key", "expected"),
    [
        (
            {"title": "*Validate* #342", "title_link": LINK},
            "title",
            "title_link",
            f"[**Validate** #342]({LINK})",
        ),
        (
            {"author_name": "x", "author_link": LINK, "title_link": OTHER},
            "author_name",
            "author_link",
            f"[x]({LINK})",
        ),
        # A bracket at its start makes no link of a title.
        (
            {"title": "[WIP] Fix the build", "title_link": LINK},
            "title",
            "title_link",
            f"[[WIP] Fix the build]({LINK})",
        ),
        # Links do not nest in Markdown.
        (
            {"title": f"see <{OTHER}|PR>", "title_link": LINK},
            "title",
            "title_link",
            f"see [PR]({OTHER})",
        ),
        ({"title": "a", "title_link": ""}, "title", "title_link", "a"),
        ({"title": "a", "title_link": 1}, "title", "title_link", "a"),
        ({"title": "a"}, "title", "title_link", "a"),
        ({"title": "", "title_link": LINK}, "title", "title_link", ""),
        ({"title": 1, "title_link": LINK}, "title", "title_link", ""),
    ],
)
def test_linked(attachment: dict, text_key: str, url_key: str, expected: str):
    assert _linked(attachment, text_key, url_key) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"see <{LINK}>", True),
        (f"<{LINK}|PR>", True),
        ("<mailto:a@example.com>", True),
        (f"on <!date^1392734382^{{date}}^{LINK}|Feb 18>", True),
        ("on <!date^1392734382^{date}|Feb 18>", False),
        (f"`<{LINK}>`", False),
        (f"`a` <{LINK}>", True),
        ("by <@U0123> in <#C1|general>", False),
        ("[WIP] Fix (the build)", False),
        ("", False),
        (1, False),
        (None, False),
    ],
)
def test_holds_link(text: object, expected: bool):
    assert _holds_link(text) == expected
