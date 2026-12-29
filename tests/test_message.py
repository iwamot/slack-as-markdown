from __future__ import annotations

from copy import deepcopy
from itertools import product

from shapes import holding, lines, paragraphs, rich, run, section, sequences

from slack_as_markdown._convert import (
    _attachment_blocks,
    _attachment_fields_markdown,
    _attachment_image_markdown,
    _attachment_markdown,
    _attachment_string,
    _linked,
    _shared_from,
    attachments_as_markdown,
    message_as_markdown,
)

LINK = "https://example.com/1"

# Strings of an attachment, all mrkdwn, with what each reads as and whether it
# holds a link of its own.
STRINGS: list[tuple[object, str, bool]] = [
    ("Validate #342", "Validate #342", False),
    ("*Status*", "**Status**", False),
    ("[WIP] Fix the build", "[WIP] Fix the build", False),
    ("`<https://example.com/2>`", "`<https://example.com/2>`", False),
    ("by <@U0123>", "by <@U0123>", False),
    ("<https://example.com/2|PR>", "[PR](https://example.com/2)", True),
    ("see <https://example.com/2>", "see https://example.com/2", True),
    ("on <!date^1392734382^{date}|Feb 18>", "on Feb 18", False),
    (
        "on <!date^1392734382^{date}^https://example.com/2|Feb 18>",
        "on [Feb 18](https://example.com/2)",
        True,
    ),
    ("", "", False),
    (None, "", False),
    (1, "", False),
]


def test_a_line_is_linked_unless_it_holds_a_link_of_its_own():
    for (text, shown, linked), url, (key, url_key) in product(
        STRINGS,
        (LINK, "", None, 1),
        (("title", "title_link"), ("author_name", "author_link")),
    ):
        attachment = holding(**{key: text, url_key: url})
        expected = shown
        if shown and url == LINK and not linked:
            expected = f"[{shown}]({LINK})"
        assert _linked(attachment, key, url_key) == expected, attachment


def test_a_string_of_an_attachment_is_mrkdwn():
    for (text, shown, _), key in product(STRINGS, ("title", "value")):
        assert _attachment_string(holding(**{key: text}), key) == shown
        assert _attachment_string({"other": text}, key) == ""


# The parts of an attachment in the order Slack draws them, each with what it
# reads as.
FIELDS: list[tuple[object, str]] = [
    (
        [
            {"title": "*Status*", "value": ":white_check_mark: Success", "short": True},
            {"title": "*Duration*", "value": "23s"},
        ],
        "**Status**\n:white_check_mark: Success\n\n**Duration**\n23s",
    ),
    (None, ""),
]
PARTS: list[list[tuple[dict, str]]] = [
    [
        (
            {"pretext": "by <https://example.com|x[bot]>"},
            "by [x[bot]](https://example.com)",
        )
    ],
    [({"author_name": "x", "author_link": LINK}, f"[x]({LINK})")],
    [({"title": "Validate", "title_link": LINK}, f"[Validate]({LINK})")],
    [({"text": "It *passed*."}, "It **passed**.")],
    [(holding(fields=fields), shown) for fields, shown in FIELDS if shown],
    [
        ({"image_url": LINK, "thumb_url": "x"}, f"[image: {LINK}]"),
        ({"thumb_url": LINK}, f"[image: {LINK}]"),
    ],
    [({"footer": "iwamot/actions"}, "iwamot/actions")],
    [({"actions": [{"type": "button", "text": "Re-run"}]}, "[buttons: Re-run]")],
]


def test_an_attachment_shows_its_parts_in_the_order_slack_draws_them():
    absent: tuple[dict, str] = ({}, "")
    for chosen in product(*([absent, *choices] for choices in PARTS)):
        attachment = {"color": "28a745", "mrkdwn_in": ["text"]}
        for part, _ in chosen:
            attachment |= part
        shown = paragraphs(text for _, text in chosen)
        assert _attachment_markdown(attachment) == shown, attachment
        # The fallback is for an attachment that shows nothing else.
        attachment["fallback"] = "Build *failed*"
        expected = shown or "Build **failed**"
        assert _attachment_markdown(attachment) == expected, attachment


def test_a_field_is_its_title_above_its_value():
    values = [(text, shown) for text, shown, _ in STRINGS]
    fields = [
        (holding(title=title, value=value), lines([named, shown]))
        for (title, named), (value, shown) in product(values, repeat=2)
    ]
    for field, shown in fields:
        for (other, below), swapped in product(
            [*fields[:3], ("not a field", ""), ({}, "")], (False, True)
        ):
            rows = [(field, shown), (other, below)]
            if swapped:
                rows.reverse()
            found = _attachment_fields_markdown([row for row, _ in rows])
            assert found == paragraphs(text for _, text in rows), rows
    for nothing in (None, "not a list", []):
        assert _attachment_fields_markdown(nothing) == ""


def test_a_picture_is_the_image_or_else_the_thumbnail():
    urls = [(LINK, LINK), ("", ""), (None, "")]
    for (image, first), (thumb, second) in product(
        urls, [("https://t", "https://t"), *urls]
    ):
        shown = first or second
        attachment = holding(image_url=image, thumb_url=thumb)
        assert _attachment_image_markdown(attachment) == (
            f"[image: {shown}]" if shown else ""
        )


def test_a_shared_message_comes_from_its_url_if_it_has_one():
    for url in (LINK, "", None, 1):
        assert _shared_from(holding(from_url=url)) == (url if url == LINK else "")


def wrap(blocks: object) -> dict:
    return {
        "team": "T0123456",
        "channel": "C0123456",
        "message": {"blocks": blocks},
    }


def test_the_blocks_are_the_attachments_own_or_those_of_the_messages_in_it():
    first, second = {"type": "divider"}, {"type": "header"}
    entries: list[tuple[object, list[dict]]] = [
        (wrap([first]), [first]),
        (wrap([second, first]), [second, first]),
        (wrap([]), []),
        (wrap(None), []),
        ({"message": {}}, []),
        ({"message": "x"}, []),
        ({}, []),
        ("x", []),
    ]
    for chosen in sequences(entries, 2):
        held = {"message_blocks": [entry for entry, _ in chosen]}
        inner = [block for _, blocks in chosen for block in blocks]
        assert _attachment_blocks(held) == inner
        for empty in (None, [], "x"):
            assert _attachment_blocks(held | {"blocks": empty}) == inner
        assert _attachment_blocks(held | {"blocks": [second]}) == [second]
    for nothing in ({}, {"message_blocks": "x"}):
        assert _attachment_blocks(nothing) == []


def test_an_attachments_blocks_win_over_the_text_and_fields_that_sum_them_up():
    said = [rich(section(run("ship it", bold=True)))]
    held: list[tuple[dict, str]] = [
        ({}, ""),
        ({"blocks": [rich()]}, ""),
        ({"blocks": said}, "**ship it**"),
        ({"message_blocks": [wrap(said)]}, "**ship it**"),
    ]
    for (where, body), shared, url in product(held, (False, True), (None, LINK, 1)):
        attachment = holding(
            author_name="someone",
            text="summary",
            fields=[{"title": "t", "value": "v"}],
            footer="Slack Conversation",
            from_url=url,
            is_msg_unfurl=shared,
        )
        # The footer of a shared message is Slack's own, in the reader's
        # language, and the link back stands in for it.
        end = "Slack Conversation"
        if shared:
            end = LINK if url == LINK else ""
        assert _attachment_markdown(attachment | where) == paragraphs(
            ["someone", body or "summary\n\nt\nv", end]
        ), attachment


ATTACHMENTS: list[tuple[object, str]] = [
    ({"text": "*first*"}, "**first**"),
    ({"fallback": "second"}, "second"),
    ({"color": "28a745"}, ""),
    ({"title": ""}, ""),
    ({}, ""),
    ("not an attachment", ""),
]


def test_attachments_are_read_in_order_with_a_blank_line_between_them():
    for chosen in sequences(ATTACHMENTS, 3):
        attachments = [attachment for attachment, _ in chosen]
        expected = paragraphs(shown for _, shown in chosen)
        assert attachments_as_markdown(attachments) == expected, attachments
    for attachments in (None, "x", {}):
        assert attachments_as_markdown(attachments) == ""


def test_a_message_is_what_it_says_above_its_attachments():
    texts = [
        ("*bold* <https://example.com|link>\n", "**bold** [link](https://example.com)"),
        ("_太字_", "*太字*"),
        ("", ""),
        (None, ""),
        (1, ""),
    ]
    blocks = [
        ([rich(section(run("from blocks")))], "from blocks"),
        ([rich()], ""),
        ([], ""),
        (None, ""),
    ]
    files = [{"id": "F0123456", "name": "picture.png", "mimetype": "image/png"}]
    for (text, written), (drawn, shown), hung, carried in product(
        texts, blocks, [None, *sequences(ATTACHMENTS, 2)], (None, files)
    ):
        attachments = None if hung is None else [a for a, _ in hung]
        attached = paragraphs(shown for _, shown in hung or ())
        # What the files hold is for the caller to fetch.
        message = holding(
            text=text, blocks=drawn, attachments=attachments, files=carried
        )
        before = deepcopy(message)
        assert message_as_markdown(message) == paragraphs(
            [shown or written, attached]
        ), message
        assert message == before
    for message in (None, "text", [], {}):
        assert message_as_markdown(message) == ""
