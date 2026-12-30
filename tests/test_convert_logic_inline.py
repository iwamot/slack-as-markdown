from __future__ import annotations

import pytest
from shapes import run

from slack_as_markdown._convert_logic import (
    _characters,
    _code_span,
    _date_text,
    _emoji_markdown,
    _inline_element,
    _inline_markdown,
    _link_markdown,
    _longest_backticks,
    _marked_styles,
    _named_by_id,
    _reference,
    _styled,
    _utc_text,
    _whole_number,
)

URL = "https://example.com/a_b"
USER = {"type": "user", "user_id": "U1"}
BOLD_USER = {"type": "user", "user_id": "U1", "style": {"bold": True}}


@pytest.mark.parametrize(
    ("elements", "as_markdown", "expected"),
    [
        (
            [run("b", bold=True), run(" and "), run("i", italic=True), "x", USER],
            True,
            "**b** and *i*<@U1>",
        ),
        (
            [run("b", bold=True), {"type": "link", "url": URL, "text": "t"}],
            False,
            f"b{URL}",
        ),
        # Slack splits a bold sentence around a mention in it.
        (
            [
                run("Ask ", bold=True),
                BOLD_USER,
                run(": now ", bold=True),
                run("or not"),
            ],
            True,
            "**Ask <@U1>: now** or not",
        ),
        # Underline has no Markdown, so it does not split the sentence either.
        (
            [run("a ", bold=True), run("b", bold=True, underline=True)],
            True,
            "**a b**",
        ),
        # Another style has markers of its own.
        (
            [run("a", bold=True), run(" b", bold=True, italic=True)],
            True,
            "**a** ***b***",
        ),
        # The label of a link carries its style itself.
        (
            [
                run("a ", bold=True),
                {"type": "link", "url": URL, "text": "t", "style": {"bold": True}},
            ],
            True,
            f"**a** [**t**]({URL})",
        ),
        ([BOLD_USER], False, "<@U1>"),
        ([], True, ""),
        (None, True, ""),
        ("x", False, ""),
        ({}, True, ""),
    ],
)
def test_inline_markdown(elements: object, as_markdown: bool, expected: str):
    assert _inline_markdown(elements, as_markdown=as_markdown) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        # Each style Slack documents, and those Markdown has no marker for.
        (run("a", bold=True), {"bold": True}),
        (run("a", italic=True), {"italic": True}),
        (run("a", strike=True), {"strike": True}),
        (run("a", code=True), {"code": True}),
        (run("a", underline=True, highlight=True, client_highlight=True), {}),
        (run("a", unlink=True), {}),
        (run("a", bold=True, italic=False, code=True), {"bold": True, "code": True}),
        # The label of a link carries the styles itself.
        ({"type": "link", "url": URL, "style": {"bold": True}}, {}),
        ({"type": "link", "url": "", "style": {"bold": True}}, {"bold": True}),
        ({"type": "text", "style": "bold"}, {}),
        ({"type": "text"}, {}),
    ],
)
def test_marked_styles(element: dict, expected: dict[str, bool]):
    assert _marked_styles(element) == expected


# Every kind Slack documents for a section has a row, with the fields it requires
# and with the optional ones that say something.
@pytest.mark.parametrize(
    ("element", "expected"),
    [
        # Characters stand for themselves, and the style is written elsewhere.
        (run("2*3*4 | &lt;", bold=True), "2*3*4 | &lt;"),
        ({"type": "text"}, ""),
        ({"type": "link", "url": URL, "text": "label"}, f"[label]({URL})"),
        ({"type": "link", "url": URL}, URL),
        ({"type": "link", "text": "label"}, "label"),
        ({"type": "link"}, ""),
        ({"type": "user", "user_id": "U0123"}, "<@U0123>"),
        ({"type": "user"}, ""),
        ({"type": "canvas_user_mention", "user_id": "U0123"}, "<@U0123>"),
        ({"type": "channel", "channel_id": "C0123"}, "<#C0123>"),
        ({"type": "usergroup", "usergroup_id": "S123"}, "<!subteam^S123>"),
        ({"type": "broadcast", "range": "here"}, "<!here>"),
        ({"type": "emoji", "name": "tada", "unicode": "1f389"}, "🎉"),
        ({"type": "date", "timestamp": 1, "fallback": "Aug 28"}, "Aug 28"),
        (
            {"type": "date", "timestamp": 1, "fallback": "Aug 28", "url": URL},
            f"[Aug 28]({URL})",
        ),
        (
            {"type": "date", "timestamp": 1, "format": "at {time}"},
            "at 1970-01-01 00:00:01 UTC",
        ),
        ({"type": "date"}, ""),
        ({"type": "color", "value": "#F405B3"}, "#F405B3"),
        ({"type": "color"}, ""),
        ({"type": "tag", "text": "In progress", "color": "blue"}, "In progress"),
        (
            {"type": "citation", "url": URL, "text": "plan", "index": 1, "details": {}},
            f"[plan]({URL})",
        ),
        (
            {"type": "work_object_mention", "entity_id": "E1", "text": "a", "url": URL},
            f"[a]({URL})",
        ),
        ({"type": "attachment_mention", "url": URL}, URL),
        ({"type": "attachment_mention", "url": URL, "text": "a"}, f"[a]({URL})"),
        ({"type": "workflow_mention", "workflow_id": "Wf1", "text": "Run"}, "Run"),
        # The title of a canvas says more than its label.
        ({"type": "canvas", "file_id": "F1", "label": "a plan"}, "a plan"),
        (
            {"type": "canvas", "file_id": "F1", "label": "a plan", "text": "Launch"},
            "Launch",
        ),
        # With words or a URL the IDs go unsaid; without, they are all there is.
        ({"type": "file", "file_id": "F1", "text": "a title"}, "a title"),
        ({"type": "file", "file_id": "F1", "url": URL}, URL),
        ({"type": "file", "file_id": "F1", "text": "a", "url": URL}, f"[a]({URL})"),
        ({"type": "file", "file_id": "F1"}, "[file: F1]"),
        ({"type": "team", "team_id": "T0123"}, "[team: T0123]"),
        # A kind Slack adds later keeps the words or the URL it carries.
        ({"type": "sticker", "text": "a sticker", "label": "x"}, "a sticker"),
        ({"type": "poll", "text": "", "fallback": "a poll"}, "a poll"),
        ({"type": "sticker", "url": URL}, URL),
        ({"type": "sticker", "sticker_id": "St1"}, ""),
        ({"text": "words"}, "words"),
        ({"type": ["link"], "text": "words"}, "words"),
        ({"type": ["file"], "file_id": "F1"}, ""),
    ],
)
def test_inline_element(element: dict, expected: str):
    assert _inline_element(element, as_markdown=True) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        # In a code block nothing is a link, and its URL is what is left of one.
        ({"type": "link", "url": URL, "text": "label"}, URL),
        ({"type": "date", "timestamp": 1, "fallback": "Aug 28", "url": URL}, URL),
        ({"type": "file", "file_id": "F1", "text": "a", "url": URL}, URL),
        (run("**x**", bold=True), "**x**"),
        (USER, "<@U1>"),
        ({"type": "emoji", "name": "partyparrot"}, ":partyparrot:"),
        ({"type": "color", "value": "#F405B3"}, "#F405B3"),
        ({"type": "file", "file_id": "F1"}, "[file: F1]"),
    ],
)
def test_inline_element_in_code(element: dict, expected: str):
    assert _inline_element(element, as_markdown=False) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ({"type": "canvas", "file_id": "F1"}, "[canvas: F1]"),
        (
            {
                "type": "canvas_message_unfurl",
                "root_message_channel": "C1",
                "root_message_ts": "1.2",
            },
            "[message: C1 1.2]",
        ),
        ({"type": "file", "file_id": "F1"}, "[file: F1]"),
        (
            {"type": "list_record", "record_id": "Rec1", "file_id": "F1"},
            "[list record: F1 Rec1]",
        ),
        ({"type": "list_record", "file_id": "F1"}, "[list record: F1]"),
        (
            {"type": "message_mention", "channel_id": "C1", "message_ts": "1.2"},
            "[message: C1 1.2]",
        ),
        (
            {
                "type": "salesforce_data_field",
                "salesforce_record_id": "001A",
                "salesforce_field_label": "Stage",
                "salesforce_field_api_name": "StageName",
            },
            "[Salesforce field: Stage StageName 001A]",
        ),
        ({"type": "team", "team_id": "T0123"}, "[team: T0123]"),
        ({"type": "team", "team_id": 1}, ""),
        ({"type": "team"}, ""),
        ({"type": "sticker", "file_id": "F1"}, ""),
        ({"type": ["team"], "team_id": "T0123"}, ""),
        ({}, ""),
    ],
)
def test_named_by_id(element: dict, expected: str):
    assert _named_by_id(element) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        # The sender's own words are shown as they are.
        (
            {"timestamp": 0, "format": "{date}", "fallback": "Feb 18th, *6:39* AM"},
            "Feb 18th, *6:39* AM",
        ),
        # One moment, however many tokens it is written in.
        ({"timestamp": 0, "format": "{date_num}"}, "1970-01-01 00:00:00 UTC"),
        (
            {"timestamp": 0, "format": "Posted {date_short_pretty} at {time_secs}!"},
            "Posted 1970-01-01 00:00:00 UTC!",
        ),
        (
            {"timestamp": 0, "format": "{ago}\n{date} {time}"},
            "1970-01-01 00:00:00 UTC",
        ),
        # Braces around no name are no token.
        (
            {"timestamp": 0, "format": "a}{b {date} }{"},
            "a}{b 1970-01-01 00:00:00 UTC }{",
        ),
        # Words without a token are all Slack shows.
        ({"timestamp": 0, "format": "soon"}, "soon"),
        # No words at all leave the date.
        ({"timestamp": 0, "format": ""}, "1970-01-01 00:00:00 UTC"),
        ({"timestamp": 0, "format": 1}, "1970-01-01 00:00:00 UTC"),
        ({"timestamp": 0, "fallback": ""}, "1970-01-01 00:00:00 UTC"),
        ({"format": "soon"}, ""),
        ({}, ""),
    ],
)
def test_date_text(element: dict, expected: str):
    assert _date_text(element) == expected


@pytest.mark.parametrize(
    ("timestamp", "expected"),
    [
        (0, "1970-01-01 00:00:00 UTC"),
        (-1, "1969-12-31 23:59:59 UTC"),
        # A day only a leap year has.
        (951_782_400, "2000-02-29 00:00:00 UTC"),
        (1_392_734_382, "2014-02-18 14:39:42 UTC"),
        # The first and the last moment Python has a date for.
        (-62_135_596_800, "0001-01-01 00:00:00 UTC"),
        (-62_135_596_801, ""),
        (253_402_300_799, "9999-12-31 23:59:59 UTC"),
        (253_402_300_800, ""),
        (10**20, ""),
        ("0", ""),
        (1.5, ""),
        (None, ""),
    ],
)
def test_utc_text(timestamp: object, expected: str):
    assert _utc_text(timestamp) == expected


@pytest.mark.parametrize(
    ("digits", "base", "expected"),
    [
        ("0", 10, 0),
        ("1392734382", 10, 1_392_734_382),
        ("-1", 10, -1),
        ("1f44d", 16, 0x1F44D),
        ("0023", 16, 0x23),
        ("1f44d", 10, None),
        ("zz", 16, None),
        ("1.5", 10, None),
        ("日", 10, None),
        ("", 10, None),
        ("", 16, None),
        # Python reads no more than 4,300 digits.
        pytest.param("9" * 5000, 10, None, id="5000 digits"),
    ],
)
def test_whole_number(digits: str, base: int, expected: int | None):
    assert _whole_number(digits, base) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ({"name": "tada", "unicode": "1f389"}, "🎉"),
        # An emoji a workspace added comes without code points.
        ({"name": "partyparrot"}, ":partyparrot:"),
        ({"name": "partyparrot", "unicode": ""}, ":partyparrot:"),
        ({"name": "tada", "unicode": "zz"}, ":tada:"),
        ({"name": "tada", "unicode": 1}, ":tada:"),
        ({"unicode": "1f389"}, "🎉"),
        ({"name": ""}, ""),
        ({"name": 1}, ""),
        ({}, ""),
    ],
)
def test_emoji_markdown(element: dict, expected: str):
    assert _emoji_markdown(element) == expected


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("1f44d", "\U0001f44d"),
        # A skin tone, a joined family, a keycap and a flag.
        ("1f44d-1f3fb", "\U0001f44d\U0001f3fb"),
        (
            "1f468-200d-1f469-200d-1f467",
            "\U0001f468\u200d\U0001f469\u200d\U0001f467",
        ),
        ("0023-fe0f-20e3", "#\ufe0f\u20e3"),
        ("1f1ef-1f1f5", "\U0001f1ef\U0001f1f5"),
        # The last code point Unicode has, and one past it.
        ("10ffff", "\U0010ffff"),
        ("110000", ""),
        # The two halves of a surrogate pair name no character, alone or
        # together; their neighbours do.
        ("d83d-de00", ""),
        ("d7ff", "\ud7ff"),
        ("d800", ""),
        ("dfff", ""),
        ("e000", "\ue000"),
        # One that names nothing leaves nothing of the others.
        ("1f44d-zz", ""),
        ("zz-1f44d", ""),
        ("1f44d-", ""),
        ("-1f44d", ""),
        ("", ""),
        ("👍", ""),
        ("f" * 5000, ""),
    ],
)
def test_characters(code: str, expected: str):
    assert _characters(code) == expected


@pytest.mark.parametrize(
    ("sigil", "identifier", "expected"),
    [
        ("@", "U0123", "<@U0123>"),
        ("!subteam^", "S123", "<!subteam^S123>"),
        ("@", "", ""),
        ("#", 1, ""),
        ("!", None, ""),
    ],
)
def test_reference(sigil: str, identifier: object, expected: str):
    assert _reference(sigil, identifier) == expected


@pytest.mark.parametrize(
    ("element", "as_markdown", "expected"),
    [
        ({"url": URL, "text": "a_b *c*"}, True, f"[a_b *c*]({URL})"),
        ({"url": URL, "text": "label"}, False, URL),
        (
            {"url": URL, "text": "b", "style": {"bold": True, "code": True}},
            True,
            f"[**`b`**]({URL})",
        ),
        ({"url": URL, "text": "b", "style": "bold"}, True, f"[b]({URL})"),
        # A truncated label is the URL cut short.
        ({"url": URL, "text": "exam…", "truncated": True}, True, URL),
        ({"url": URL, "text": "exam…", "truncated": False}, True, f"[exam…]({URL})"),
        # A label that says no more than the URL is none.
        ({"url": URL, "text": URL}, True, URL),
        ({"url": URL, "text": ""}, True, URL),
        ({"url": URL, "text": " \n"}, True, URL),
        ({"url": URL, "text": 1}, True, URL),
        ({"url": URL}, True, URL),
        # A Markdown link ends where its paragraph does, and spaces around its
        # words stay out of it.
        (
            {"url": URL, "text": " one\ntwo\n\nthree ", "style": {"bold": True}},
            True,
            f" [**one\ntwo**]({URL})\n\n[**three**]({URL}) ",
        ),
        ({"url": "", "text": "label"}, True, "label"),
        ({"url": 1, "text": "label"}, False, "label"),
        ({"text": 1}, True, ""),
        ({}, True, ""),
    ],
)
def test_link_markdown(element: dict, as_markdown: bool, expected: str):
    assert _link_markdown(element, as_markdown=as_markdown) == expected


@pytest.mark.parametrize(
    ("text", "style", "expected"),
    [
        ("hi", {"bold": True}, "**hi**"),
        ("日本語", {"italic": True}, "*日本語*"),
        ("hi", {"strike": True}, "~~hi~~"),
        ("hi", {"code": True}, "`hi`"),
        ("hi", {"underline": True}, "hi"),
        ("hi", {"bold": False}, "hi"),
        ("hi", {}, "hi"),
        # Code goes innermost, since nothing inside code is formatting.
        (
            "hi",
            {"code": True, "bold": True, "italic": True, "strike": True},
            "~~***`hi`***~~",
        ),
        ("a`b", {"code": True, "bold": True}, "**``a`b``**"),
        # Markdown reads a marker by what stands right against it.
        ("\n  two words ", {"bold": True}, "\n  **two words** "),
        ("  ", {"bold": True}, "  "),
        ("\n", {"code": True}, "\n"),
        ("", {"bold": True}, ""),
        # What stays one paragraph stays in one pair of markers.
        ("one\ntwo", {"bold": True}, "**one\ntwo**"),
        ("one \n  two", {"bold": True}, "**one \n  two**"),
        ("one\r\ntwo", {"bold": True}, "**one\r\ntwo**"),
        # A line of nothing but spaces and tabs is blank, and ends a paragraph.
        ("one\n\ntwo", {"bold": True}, "**one**\n\n**two**"),
        ("one\n\n\ntwo", {"code": True}, "`one`\n\n\n`two`"),
        ("one\n \ntwo", {"italic": True}, "*one*\n \n*two*"),
        ("one\n\t \ntwo", {"strike": True}, "~~one~~\n\t \n~~two~~"),
        ("one \n\n two", {"bold": True}, "**one** \n\n **two**"),
        ("one\r\n\r\ntwo", {"bold": True}, "**one**\r\n\r\n**two**"),
        (
            "\n\none two\n\nthree\nfour\n\n",
            {"bold": True},
            "\n\n**one two**\n\n**three\nfour**\n\n",
        ),
    ],
)
def test_styled(text: str, style: dict, expected: str):
    assert _styled(text, style) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a", "`a`"),
        # CommonMark closes code by as many backticks as opened it.
        ("a`b", "``a`b``"),
        ("a``b`c", "```a``b`c```"),
        # It takes one space off both ends where both have one.
        ("`a", "`` `a ``"),
        ("a`", "`` a` ``"),
        ("```", "```` ``` ````"),
    ],
)
def test_code_span(text: str, expected: str):
    assert _code_span(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", 0),
        ("a", 0),
        ("`", 1),
        ("a``b`c", 2),
        ("`\n``` ``", 3),
    ],
)
def test_longest_backticks(text: str, expected: int):
    assert _longest_backticks(text) == expected
