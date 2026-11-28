from __future__ import annotations

from itertools import product

from slack_as_markdown import (
    attachments_as_markdown,
    blocks_as_markdown,
    message_as_markdown,
)


def _rich(*elements: dict) -> list[dict]:
    return [{"type": "rich_text", "elements": list(elements)}]


def _section(text: str) -> dict:
    return {"type": "rich_text_section", "elements": [{"type": "text", "text": text}]}


# --- elements Slack may add ---------------------------------------------------


def test_an_unknown_element_reads_on_a_line_of_its_own():
    element = {
        "type": "rich_text_callout",
        "elements": [{"type": "text", "text": "inner"}],
        "fallback": {
            "type": "rich_text_section",
            "elements": [{"type": "text", "text": "shown", "style": {"bold": True}}],
        },
    }
    assert blocks_as_markdown(
        _rich(_section("before\n"), element, _section("after"))
    ) == ("before\n**shown**\nafter")


def test_an_unknown_element_without_a_fallback_keeps_its_words():
    element = {
        "type": "rich_text_callout",
        "elements": [{"type": "text", "text": "inner"}],
    }
    assert blocks_as_markdown(_rich(_section("before"), element)) == "before\ninner"


def test_an_unknown_element_with_nothing_to_read_adds_nothing():
    assert blocks_as_markdown(
        _rich(_section("only"), {"type": "rich_text_callout"})
    ) == ("only")


def test_a_divider_without_a_fallback_is_a_rule():
    divider = {"type": "rich_text_divider", "fallback": None}
    assert blocks_as_markdown(_rich(_section("above"), divider)) == "above\n\n---"


def test_a_rule_under_a_paragraph_line_stays_a_rule():
    # Without the blank line, Markdown reads `---` under a line as that
    # line's heading underline.
    divider = {"type": "rich_text_divider"}
    cases = [
        (_rich(_section("line\n"), divider), "line\n\n---"),
        (_rich(_section("para\n\n"), divider), "para\n\n---"),
        (_rich(divider, _section("after")), "---\nafter"),
    ]
    for blocks, expected in cases:
        assert blocks_as_markdown(blocks) == expected


def test_an_unknown_inline_element_keeps_the_words_it_carries():
    elements = [
        {"type": "text", "text": "use "},
        {"type": "color", "value": "#F405B3"},
        {"type": "text", "text": ", "},
        {"type": "sticker", "text": "a sticker"},
        {"type": "text", "text": ", "},
        {"type": "poll", "fallback": "a poll"},
        {"type": "text", "text": " and "},
        {"type": "team", "team_id": "T0123456"},
    ]
    section = {"type": "rich_text_section", "elements": elements}
    assert blocks_as_markdown(_rich(section)) == "use #F405B3, a sticker, a poll and "


# --- headings -------------------------------------------------------------------


def test_a_heading_is_written_at_its_level():
    headings = [
        {
            "type": "rich_text_header",
            "level": level,
            "elements": [{"type": "text", "text": f"h{level}"}],
        }
        for level in (1, 2, 3)
    ]
    assert blocks_as_markdown(_rich(*headings)) == "# h1\n## h2\n### h3"


def test_a_heading_without_a_level_it_can_be_written_at_is_level_one():
    for level in (None, 0, 7, "2"):
        heading = {
            "type": "rich_text_header",
            "elements": [{"type": "text", "text": "h"}],
        }
        if level is not None:
            heading["level"] = level
        assert blocks_as_markdown(_rich(heading)) == "# h"


def test_an_empty_heading_adds_nothing():
    heading = {
        "type": "rich_text_header",
        "level": 1,
        "elements": [{"type": "text", "text": " "}],
    }
    assert blocks_as_markdown(_rich(_section("text"), heading)) == "text"


# --- emoji ----------------------------------------------------------------------


def test_an_emoji_without_code_points_keeps_its_name():
    custom = {"type": "emoji", "name": "partyparrot"}
    assert blocks_as_markdown(
        _rich({"type": "rich_text_section", "elements": [custom]})
    ) == (":partyparrot:")


def test_an_emoji_naming_nothing_adds_nothing():
    for emoji in ({"type": "emoji"}, {"type": "emoji", "unicode": "", "name": ""}):
        section = {
            "type": "rich_text_section",
            "elements": [{"type": "text", "text": "a"}, emoji],
        }
        assert blocks_as_markdown(_rich(section)) == "a"


def test_underline_has_no_markdown_and_is_left_as_text():
    section = {
        "type": "rich_text_section",
        "elements": [
            {"type": "text", "text": "under", "style": {"underline": True}},
            {
                "type": "text",
                "text": " both",
                "style": {"underline": True, "bold": True},
            },
        ],
    }
    assert blocks_as_markdown(_rich(section)) == "under **both**"


def test_lists_of_both_kinds_nest_inside_each_other():
    def item_list(style: str, indent: int, text: str) -> dict:
        return {
            "type": "rich_text_list",
            "style": style,
            "indent": indent,
            "elements": [_section(text)],
        }

    blocks = _rich(
        item_list("ordered", 0, "first"),
        item_list("bullet", 1, "under first"),
        item_list("bullet", 0, "second"),
        item_list("ordered", 1, "under second"),
    )
    assert blocks_as_markdown(blocks) == (
        "1. first\n    - under first\n- second\n    1. under second"
    )


def test_a_shared_message_is_read_from_its_blocks_under_its_author():
    # A forwarded message: the forwarder's comment is the message, and the
    # original is an attachment Slack builds, its footer in the reader's
    # language.
    message = {
        "text": "have a look",
        "blocks": _rich(_section("have a look")),
        "attachments": [
            {
                "is_share": True,
                "is_msg_unfurl": True,
                "author_name": "someone",
                "author_link": "https://example.slack.com/team/U0123456",
                "text": "Plan\n• ship it",
                "blocks": _rich(
                    {
                        "type": "rich_text_header",
                        "level": 1,
                        "elements": [{"type": "text", "text": "Plan"}],
                    },
                    {
                        "type": "rich_text_list",
                        "style": "bullet",
                        "indent": 0,
                        "elements": [_section("ship it")],
                    },
                ),
                "footer": "Slack Conversation",
                "from_url": "https://example.slack.com/archives/C0123456/p1700000000000100",
            }
        ],
    }
    assert message_as_markdown(message) == (
        "have a look\n\n"
        "[someone](https://example.slack.com/team/U0123456)\n\n"
        "# Plan\n- ship it\n\n"
        "https://example.slack.com/archives/C0123456/p1700000000000100"
    )


def test_a_shared_message_in_an_event_is_read_from_its_message_blocks():
    attachment = {
        "is_share": True,
        "is_msg_unfurl": True,
        "text": "Plan\n• ship it",
        "message_blocks": [
            {
                "team": "T0123456",
                "channel": "C0123456",
                "ts": "1700000000.000100",
                "message": {
                    "blocks": _rich(
                        {
                            "type": "rich_text_header",
                            "level": 1,
                            "elements": [{"type": "text", "text": "Plan"}],
                        },
                        {
                            "type": "rich_text_list",
                            "style": "bullet",
                            "indent": 0,
                            "elements": [_section("ship it")],
                        },
                    )
                },
            }
        ],
        "from_url": "https://example.slack.com/archives/C0123456/p1700000000000100",
    }
    assert attachments_as_markdown([attachment]) == (
        "# Plan\n- ship it\n\n"
        "https://example.slack.com/archives/C0123456/p1700000000000100"
    )


def test_an_app_attachment_with_blocks_keeps_its_footer():
    attachment = {
        "text": "summary",
        "fields": [{"title": "t", "value": "v"}],
        "blocks": _rich(_section("from blocks")),
        "footer": "from the app",
    }
    assert attachments_as_markdown([attachment]) == "from blocks\n\nfrom the app"


def test_an_attachment_whose_blocks_say_nothing_falls_back_to_its_text():
    attachment = {"text": "summary", "blocks": [{"type": "rich_text", "elements": []}]}
    assert attachments_as_markdown([attachment]) == "summary"


def test_a_shared_message_without_a_link_back_still_reads():
    attachment = {
        "is_msg_unfurl": True,
        "blocks": _rich(_section("shared")),
        "footer": "x",
    }
    assert attachments_as_markdown([attachment]) == "shared"


# --- the whole message ----------------------------------------------------------


def test_a_message_without_blocks_is_read_from_its_text():
    assert message_as_markdown({"text": "*bold* <https://example.com|link>"}) == (
        "**bold** [link](https://example.com)"
    )


def test_a_message_whose_blocks_say_nothing_is_read_from_its_text():
    message = {"text": "said", "blocks": [{"type": "rich_text", "elements": []}]}
    assert message_as_markdown(message) == "said"


def test_the_blocks_win_over_the_text():
    message = {"text": "_太字_", "blocks": _rich(_section("from blocks"))}
    assert message_as_markdown(message) == "from blocks"


def test_attachments_come_under_what_the_message_says():
    message = {"text": "look", "attachments": [{"text": "attached"}]}
    assert message_as_markdown(message) == "look\n\nattached"


def test_a_message_of_attachments_alone_reads_as_them():
    assert message_as_markdown({"attachments": [{"text": "attached"}]}) == "attached"


def test_the_files_a_message_carries_are_not_read():
    message = {
        "text": "with a picture",
        "files": [{"id": "F0123456", "name": "picture.png", "mimetype": "image/png"}],
    }
    assert message_as_markdown(message) == "with a picture"


def test_what_is_not_a_message_reads_as_nothing():
    for message in (None, "text", [], {}, {"text": None}):
        assert message_as_markdown(message) == ""


def test_the_readme_example_reads_as_shown():
    message = {
        "type": "message",
        "text": "Release notes\n*Fixed* the login loop :tada:",
        "blocks": _rich(
            {
                "type": "rich_text_header",
                "level": 2,
                "elements": [{"type": "text", "text": "Release notes"}],
            },
            {
                "type": "rich_text_list",
                "style": "bullet",
                "indent": 0,
                "elements": [
                    {
                        "type": "rich_text_section",
                        "elements": [
                            {"type": "text", "text": "Fixed", "style": {"bold": True}},
                            {"type": "text", "text": " the login loop "},
                            {"type": "emoji", "name": "tada", "unicode": "1f389"},
                        ],
                    }
                ],
            },
        ),
    }
    assert (
        message_as_markdown(message)
        == "## Release notes\n- **Fixed** the login loop 🎉"
    )


# --- blocks Slack may add ------------------------------------------------------


def test_an_unknown_block_is_read_for_the_text_among_its_elements():
    block = {
        "type": "callout",
        "elements": [
            {"type": "plain_text", "text": "one"},
            {"type": "image", "image_url": "https://example.com/a.png"},
            {"type": "mrkdwn", "text": "_two_"},
        ],
    }
    assert blocks_as_markdown([block]) == "one\n*two*"


def test_an_unknown_block_holding_no_text_adds_nothing():
    assert (
        blocks_as_markdown([{"type": "callout"}, {"type": "callout", "elements": "x"}])
        == ""
    )


# --- properties -----------------------------------------------------------------


def test_an_emoji_is_the_characters_its_code_points_name():
    # Single emoji, a skin tone, a joined sequence, a keycap and a flag are
    # all code points joined by `-`, those under four digits written with
    # leading zeros (`0023-fe0f-20e3`, observed 2026-11-28).
    points = (0x1F44D, 0x1F3FB, 0x1F468, 0x200D, 0x1F469, 0x23, 0xFE0F, 0x20E3, 0x1F1EF)
    for size in range(1, 4):
        for chosen, width in product(product(points, repeat=size), (0, 4)):
            emoji = {
                "type": "emoji",
                "name": "any",
                "unicode": "-".join(f"{point:0{width}x}" for point in chosen),
            }
            section = {"type": "rich_text_section", "elements": [emoji]}
            assert blocks_as_markdown(_rich(section)) == "".join(map(chr, chosen))
    family = (0x1F468, 0x200D, 0x1F469, 0x200D, 0x1F467)
    emoji = {
        "type": "emoji",
        "name": "family",
        "unicode": "1f468-200d-1f469-200d-1f467",
    }
    section = {"type": "rich_text_section", "elements": [emoji]}
    assert blocks_as_markdown(_rich(section)) == "".join(map(chr, family))


def test_an_unknown_element_reads_as_its_fallback_would():
    styled = {"type": "text", "text": "shown", "style": {"bold": True}}
    fallbacks = [
        {"type": "rich_text_section", "elements": [styled]},
        {"type": "rich_text_section", "elements": [{"type": "text", "text": "a\nb"}]},
        {"type": "rich_text_quote", "elements": [styled]},
        {
            "type": "rich_text_preformatted",
            "elements": [{"type": "text", "text": "x = 1"}],
        },
        {"type": "rich_text_header", "level": 2, "elements": [styled]},
        {
            "type": "rich_text_list",
            "style": "ordered",
            "indent": 0,
            "elements": [_section("one")],
        },
    ]
    inners = (None, [{"type": "text", "text": "inner"}])
    for fallback, inner in product(fallbacks, inners):
        element = {"type": "rich_text_callout", "fallback": fallback}
        if inner is not None:
            element["elements"] = inner
        assert blocks_as_markdown(_rich(element)) == blocks_as_markdown(_rich(fallback))


def test_an_unknown_block_reads_its_text_as_a_section_would():
    texts = [
        {"type": "mrkdwn", "text": "*heads up*"},
        {"type": "mrkdwn", "text": "_i_ and <https://example.com|a link>"},
        {"type": "plain_text", "text": "*as typed*"},
        {"type": "mrkdwn", "text": ""},
    ]
    for text in texts:
        unknown = {"type": "callout", "text": text}
        section = {"type": "section", "text": text}
        assert blocks_as_markdown([unknown]) == blocks_as_markdown([section])
