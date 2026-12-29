from __future__ import annotations

from datetime import datetime
from itertools import pairwise, product

from shapes import HEADING_LEVELS, holding, run, section, sequences

from slack_as_markdown._convert import (
    _bordered,
    _checkbox,
    _code_span,
    _date_text,
    _emoji_markdown,
    _fenced,
    _inline_element,
    _inline_markdown,
    _line_break,
    _link_markdown,
    _list_markdown,
    _list_start,
    _longest_backticks,
    _marked_styles,
    _preformatted_markdown,
    _quote_markdown,
    _quoted,
    _reference,
    _rich_header_markdown,
    _rich_text_markdown,
    _styled,
    _unknown_element_markdown,
    _with_prefix,
)

URL = "https://example.com/a_b"

# Inline elements: what each reads as, and what it reads as in a code block,
# where nothing is formatting. Every kind Slack documents for a section is here,
# with the fields it requires and with the optional ones that say something.
INLINE: list[tuple[object, str, str]] = [
    (run("hi"), "hi", "hi"),
    (run("2*3*4"), "2*3*4", "2*3*4"),
    (run("a|b"), "a|b", "a|b"),
    ({"type": "text"}, "", ""),
    ({"type": "link", "url": URL, "text": "label"}, f"[label]({URL})", URL),
    (
        {"type": "link", "url": URL, "text": "b", "style": {"bold": True}},
        f"[**b**]({URL})",
        URL,
    ),
    ({"type": "link", "url": URL, "text": URL}, URL, URL),
    ({"type": "link", "url": URL, "text": "exam…", "truncated": True}, URL, URL),
    ({"type": "link", "url": URL}, URL, URL),
    ({"type": "link", "text": "label"}, "label", "label"),
    ({"type": "link"}, "", ""),
    ({"type": "user", "user_id": "U0123"}, "<@U0123>", "<@U0123>"),
    ({"type": "user"}, "", ""),
    ({"type": "channel", "channel_id": "C0123"}, "<#C0123>", "<#C0123>"),
    (
        {"type": "usergroup", "usergroup_id": "S123"},
        "<!subteam^S123>",
        "<!subteam^S123>",
    ),
    ({"type": "broadcast", "range": "here"}, "<!here>", "<!here>"),
    ({"type": "emoji", "name": "tada", "unicode": "1f389"}, "🎉", "🎉"),
    ({"type": "emoji", "name": "partyparrot"}, ":partyparrot:", ":partyparrot:"),
    ({"type": "emoji", "unicode": "", "name": ""}, "", ""),
    ({"type": "emoji"}, "", ""),
    ({"type": "date", "timestamp": 1, "fallback": "Aug 28"}, "Aug 28", "Aug 28"),
    (
        {"type": "date", "timestamp": 1, "format": "at {time}"},
        "at 1970-01-01 00:00:01 UTC",
        "at 1970-01-01 00:00:01 UTC",
    ),
    ({"type": "date"}, "", ""),
    ({"type": "color", "value": "#F405B3"}, "#F405B3", "#F405B3"),
    ({"type": "color"}, "", ""),
    (
        {"type": "date", "timestamp": 1, "fallback": "Aug 28", "url": URL},
        f"[Aug 28]({URL})",
        URL,
    ),
    ({"type": "canvas_user_mention", "user_id": "U0123"}, "<@U0123>", "<@U0123>"),
    (
        {"type": "tag", "text": "In progress", "color": "blue"},
        "In progress",
        "In progress",
    ),
    (
        {"type": "citation", "url": URL, "text": "plan", "index": 1, "details": {}},
        f"[plan]({URL})",
        URL,
    ),
    (
        {"type": "work_object_mention", "entity_id": "E1", "app_id": "A1"}
        | {"text": "a task", "url": URL},
        f"[a task]({URL})",
        URL,
    ),
    ({"type": "attachment_mention", "url": URL}, URL, URL),
    (
        {"type": "attachment_mention", "url": URL, "text": "a doc"},
        f"[a doc]({URL})",
        URL,
    ),
    (
        {"type": "workflow_mention", "workflow_id": "Wf1", "text": "Run"}
        | {"function_trigger_id": "Ft1"},
        "Run",
        "Run",
    ),
    (
        {"type": "workflow_mention", "workflow_id": "Wf1", "text": "Run"}
        | {"function_trigger_id": "Ft1", "url": URL},
        f"[Run]({URL})",
        URL,
    ),
    # The title of a canvas says more than its label.
    ({"type": "canvas", "file_id": "F1", "label": "a plan"}, "a plan", "a plan"),
    (
        {"type": "canvas", "file_id": "F1", "label": "a plan", "text": "Launch"}
        | {"url": URL},
        f"[Launch]({URL})",
        URL,
    ),
    # Without words or a URL, the IDs are all there is to say.
    *(
        (element, shown, shown)
        for element, shown in (
            ({"type": "canvas", "file_id": "F1"}, "[canvas: F1]"),
            ({"type": "file", "file_id": "F1"}, "[file: F1]"),
            ({"type": "list_record", "file_id": "F1"}, "[list record: F1]"),
            (
                {"type": "list_record", "file_id": "F1", "record_id": "Rec1"},
                "[list record: F1 Rec1]",
            ),
            (
                {"type": "message_mention", "channel_id": "C1", "message_ts": "1.2"},
                "[message: C1 1.2]",
            ),
            (
                {"type": "canvas_message_unfurl", "root_message_channel": "C1"}
                | {"root_message_ts": "1.2"},
                "[message: C1 1.2]",
            ),
            ({"type": "team", "team_id": "T0123"}, "[team: T0123]"),
            (
                {"type": "salesforce_data_field", "salesforce_record_id": "001A"},
                "[Salesforce field: 001A]",
            ),
            (
                {"type": "salesforce_data_field", "salesforce_record_id": "001A"}
                | {
                    "salesforce_field_label": "Stage",
                    "salesforce_field_api_name": "StageName",
                },
                "[Salesforce field: Stage StageName 001A]",
            ),
        )
    ),
    # Those with a title, a URL or both are read through them instead.
    *(
        ({"type": kind} | ids | holding(text=text, url=url), shown, code)
        for kind, ids in (
            ("file", {"file_id": "F1"}),
            ("canvas", {"file_id": "F1"}),
            ("list_record", {"file_id": "F1", "record_id": "Rec1"}),
            ("message_mention", {"channel_id": "C1", "message_ts": "1.2"}),
        )
        for text, url, shown, code in (
            ("a title", None, "a title", "a title"),
            (None, URL, URL, URL),
            ("a title", URL, f"[a title]({URL})", URL),
        )
    ),
    # A kind Slack adds later keeps the words or the URL it carries.
    ({"type": "sticker", "text": "a sticker"}, "a sticker", "a sticker"),
    ({"type": "poll", "fallback": "a poll"}, "a poll", "a poll"),
    ({"type": "sticker", "url": URL}, URL, URL),
    ({"type": "sticker", "sticker_id": "St1"}, "", ""),
    ("not an element", "", ""),
]


def test_an_inline_element_is_formatted_except_in_a_code_block():
    for element, markdown, code in INLINE:
        if isinstance(element, dict):
            assert _inline_element(element, as_markdown=True) == markdown, element
            assert _inline_element(element, as_markdown=False) == code, element


def test_inline_elements_are_read_one_after_another():
    for chosen in sequences(INLINE, 2):
        elements = [element for element, _, _ in chosen]
        markdown = "".join(shown for _, shown, _ in chosen)
        code = "".join(characters for _, _, characters in chosen)
        assert _inline_markdown(elements) == markdown, elements
        assert _inline_markdown(elements, as_markdown=False) == code, elements
    for elements in (None, "x", {}):
        assert _inline_markdown(elements) == ""


# Every kind that can be styled where it has no URL, and what it reads as.
STYLED_KINDS = [
    (run("words"), "words"),
    ({"type": "user", "user_id": "U1"}, "<@U1>"),
    ({"type": "canvas_user_mention", "user_id": "U1"}, "<@U1>"),
    ({"type": "channel", "channel_id": "C1"}, "<#C1>"),
    ({"type": "usergroup", "usergroup_id": "S1"}, "<!subteam^S1>"),
    ({"type": "broadcast", "range": "channel"}, "<!channel>"),
    ({"type": "emoji", "name": "partyparrot"}, ":partyparrot:"),
    ({"type": "emoji", "name": "tada", "unicode": "1f389"}, "🎉"),
    ({"type": "date", "timestamp": 1, "fallback": "Aug 28"}, "Aug 28"),
    ({"type": "color", "value": "#F405B3"}, "#F405B3"),
    ({"type": "tag", "text": "done"}, "done"),
    ({"type": "team", "team_id": "T1"}, "[team: T1]"),
]
# Styles as Slack documents them, and the markers each is written with.
STYLES: list[tuple[object, str, str]] = [
    ({"bold": True}, "**", "**"),
    ({"italic": True}, "*", "*"),
    ({"strike": True, "bold": False}, "~~", "~~"),
    ({"bold": True, "italic": True, "underline": True}, "***", "***"),
    # Markdown has no marker for these.
    ({"underline": True, "highlight": True, "client_highlight": True}, "", ""),
    ({"unlink": True}, "", ""),
    ({}, "", ""),
    (None, "", ""),
    ("not a dict", "", ""),
]


def test_a_style_goes_around_an_element_of_any_kind():
    for (element, shown), (style, opening, closing) in product(STYLED_KINDS, STYLES):
        styled = element | holding(style=style)
        assert _inline_markdown([styled]) == f"{opening}{shown}{closing}", styled
        assert _inline_markdown([styled], as_markdown=False) == shown, styled


def test_a_styled_sentence_is_marked_once_however_slack_splits_it():
    pieces = [(run("Ask "), "Ask "), (run(": now"), ": now"), *STYLED_KINDS[1:6]]
    for chosen, (style, opening, closing) in product(sequences(pieces, 3), STYLES):
        if not chosen:
            continue
        elements = [element | holding(style=style) for element, _ in chosen]
        said = "".join(shown for _, shown in chosen)
        words = said.rstrip()
        expected = f"{opening}{words}{closing}{said[len(words) :]}"
        assert _inline_markdown(elements) == expected, elements
        # What is written plainly next to it stays outside the markers.
        around = [run("a "), *elements, run(" z")]
        assert _inline_markdown(around) == f"a {expected} z", elements


def test_the_styles_around_an_element_are_those_markdown_can_write():
    names = ("bold", "italic", "strike", "code", "underline", "unlink")
    for values in product((None, False, True), repeat=len(names)):
        style = holding(**dict(zip(names, values, strict=True)))
        written = {name for name in names[:4] if style.get(name)}
        found = _marked_styles({"type": "text", "style": style})
        assert found == dict.fromkeys(written, True), style
        # The label of a link carries the styles itself.
        assert _marked_styles({"type": "link", "url": URL, "style": style}) == {}
    for style in (None, "not a dict"):
        assert _marked_styles(holding(type="text", style=style)) == {}


def test_styles_wrap_the_words_and_not_the_spaces_around_them():
    # Underline has no Markdown. The markers nest in one order, code
    # innermost, since nothing inside code is formatting.
    names = ("strike", "bold", "italic", "code", "underline")
    markers = ("~~", "**", "*", "`", "")
    for chosen in product([False, True], repeat=len(names)):
        style = dict(zip(names, chosen, strict=True))
        opening = "".join(m for m, on in zip(markers, chosen, strict=True) if on)
        closing = "".join(
            m for m, on in zip(markers[::-1], chosen[::-1], strict=True) if on
        )
        for before, words, after in product(
            ("", " ", "\n "), ("hi", "two words", "日本語"), ("", " ")
        ):
            shown = f"{before}{opening}{words}{closing}{after}"
            assert _styled(f"{before}{words}{after}", style) == shown, style
        # Spaces alone have no words to wrap.
        assert [_styled(blank, style) for blank in ("", "  ", "\n")] == ["", "  ", "\n"]


# What may stand between two words of one text: what leaves them in one
# paragraph, and what has a blank line in it, which Markdown takes for a line
# of nothing but spaces and tabs.
WITHIN_A_PARAGRAPH = (" ", "\n", " \n", "\n  ", "\r\n")
BETWEEN_PARAGRAPHS = (
    "\n\n",
    "\n\n\n",
    "\n \n",
    "\n\t \n",
    " \n\n ",
    "\n \n\n",
    "\r\n\r\n",
)


def marked_by_paragraph(
    words: tuple[str, ...], gaps: tuple[str, ...], opening: str, closing: str
) -> str:
    """The words with the gaps between them, each paragraph inside the markers."""
    first, *rest = words
    shown = f"{opening}{first}"
    for gap, word in zip(gaps, rest, strict=True):
        between = f"{closing}{gap}{opening}" if gap in BETWEEN_PARAGRAPHS else gap
        shown += f"{between}{word}"
    return f"{shown}{closing}"


def test_each_paragraph_of_a_styled_text_or_label_is_marked_on_its_own():
    styles = [
        ({"bold": True}, "**", "**"),
        ({"italic": True}, "*", "*"),
        ({"strike": True}, "~~", "~~"),
        ({"code": True}, "`", "`"),
        (
            {"bold": True, "italic": True, "strike": True, "code": True},
            "~~***`",
            "`***~~",
        ),
        ({"underline": True}, "", ""),
        ({}, "", ""),
    ]
    words = ("one", "two", "three")
    gaps = product((*WITHIN_A_PARAGRAPH, *BETWEEN_PARAGRAPHS), repeat=2)
    edges = ("", " ", "\n", "\n\n")
    for between, (style, opening, closing), before, after in product(
        gaps, styles, edges, edges
    ):
        text = f"{before}{marked_by_paragraph(words, between, '', '')}{after}"
        styled = marked_by_paragraph(words, between, opening, closing)
        assert _styled(text, style) == f"{before}{styled}{after}", (text, style)
        link = {"type": "link", "url": URL, "text": text, "style": style}
        linked = marked_by_paragraph(
            words, between, f"[{opening}", f"{closing}]({URL})"
        )
        assert _link_markdown(link, as_markdown=True) == f"{before}{linked}{after}"


def test_a_link_is_labelled_only_by_words_of_its_own():
    labels = [
        ("label", "label"),
        ("a_b *c*", "a_b *c*"),
        (URL, None),
        ("", None),
        (" ", None),
        ("\n\n", None),
        (None, None),
        (1, None),
    ]
    styles = [(None, ""), ("not a dict", ""), ({"bold": True}, "**"), ({}, "")]
    for (text, label), (style, marker), truncated, as_markdown in product(
        labels, styles, (None, False, True), (False, True)
    ):
        element = holding(
            type="link", url=URL, text=text, style=style, truncated=truncated
        )
        # A truncated label is the URL cut short.
        labelled = label is not None and truncated is not True and as_markdown
        expected = f"[{marker}{label}{marker}]({URL})" if labelled else URL
        assert _link_markdown(element, as_markdown=as_markdown) == expected, element
        for url in (None, "", 1):
            pointless = holding(type="link", url=url, text=text)
            assert _link_markdown(pointless, as_markdown=as_markdown) == (
                text if isinstance(text, str) else ""
            )


def test_a_reference_is_written_as_slack_reads_it():
    for sigil, identifier in product(("@", "#", "!", "!subteam^"), ("U0123", "here")):
        assert _reference(sigil, identifier) == f"<{sigil}{identifier}>"
        for nothing in (None, "", 1):
            assert _reference(sigil, nothing) == ""


def test_a_date_is_the_senders_words_or_else_its_moment_in_utc():
    moments = (0, -1, 86_399, 951_782_400, 1_720_710_212, 253_402_300_799)
    # What stands around the tokens, and the tokens between.
    forms = [
        (f"{before}{tokens}{after}", before, after)
        for before, tokens, after in product(
            ("", "Posted ", "a}{b "),
            (
                "{date_num}",
                "{date_short_pretty} at {time_secs}",
                "{ago}\n{date} {time}",
            ),
            ("", " sharp", " }{"),
        )
    ]
    for moment, (form, before, after) in product(moments, forms):
        shown = _date_text({"timestamp": moment, "format": form})
        assert shown.startswith(before), form
        assert shown.endswith(f" UTC{after}"), form
        written = shown[len(before) :].removesuffix(f" UTC{after}")
        assert datetime.fromisoformat(f"{written}+00:00").timestamp() == moment
        for fallback in ("", None):
            element = holding(timestamp=moment, format=form, fallback=fallback)
            assert _date_text(element) == shown
        said = {"timestamp": moment, "format": form, "fallback": "Aug 28"}
        assert _date_text(said) == "Aug 28"
    # Words without a token are all Slack shows; no words at all leave the date.
    assert _date_text({"timestamp": 0, "format": "soon"}) == "soon"
    for form in (None, "", 1):
        shown = _date_text(holding(timestamp=0, format=form))
        assert shown == "1970-01-01 00:00:00 UTC"
    for timestamp in (None, "0", 10**20, -(10**20)):
        assert _date_text(holding(timestamp=timestamp, format="{date}")) == ""


def test_an_emoji_is_the_characters_its_code_points_name():
    # Single emoji, a skin tone, a joined sequence, a keycap and a flag are
    # all code points joined by `-`, those under four digits written with
    # leading zeros (`0023-fe0f-20e3`, observed 2026-11-28).
    points = (0x1F44D, 0x1F3FB, 0x1F468, 0x200D, 0x1F469, 0x23, 0xFE0F, 0x20E3, 0x1F1EF)
    family = (0x1F468, 0x200D, 0x1F469, 0x200D, 0x1F467)
    for chosen, width in product([*sequences(points, 3), family], (0, 4)):
        if chosen:
            code = "-".join(f"{point:0{width}x}" for point in chosen)
            emoji = {"type": "emoji", "name": "any", "unicode": code}
            assert _emoji_markdown(emoji) == "".join(map(chr, chosen))


def test_an_emoji_without_code_points_keeps_its_name():
    names = [("partyparrot", ":partyparrot:"), ("", ""), (None, ""), (1, "")]
    for (name, shown), code in product(names, (None, "", 1)):
        assert _emoji_markdown(holding(type="emoji", name=name, unicode=code)) == shown


# Runs of inline elements, each with what it reads as.
RUNS: list[tuple[object, str]] = [
    ([run("said")], "said"),
    ([run("b", bold=True), run(" and "), run("i", italic=True)], "**b** and *i*"),
    ([run("one\ntwo")], "one\ntwo"),
    ([], ""),
    (None, ""),
]


def test_a_heading_is_written_at_its_level_or_at_the_top_one():
    for (elements, title), (level, depth) in product(RUNS, HEADING_LEVELS):
        element = holding(type="rich_text_header", level=level, elements=elements)
        expected = f"{'#' * depth} {title}\n" if title else ""
        assert _rich_header_markdown(element) == expected, element
    for spaces in (" ", "\n"):
        around = {"elements": [run(f"{spaces}Title{spaces}")]}
        assert _rich_header_markdown(around) == "# Title\n"
        assert _rich_header_markdown({"elements": [run(spaces)]}) == ""


def test_every_line_of_a_quote_is_marked():
    for texts in sequences(["one", "two words", ""], 3):
        text = "\n".join(texts)
        shown = _quote_markdown([run(text)])
        body = text.strip("\n")
        # Taking the marks off gives the text back.
        read = shown.splitlines()
        assert all(line.startswith("> ") for line in read), text
        assert [line[2:] for line in read] == (body.split("\n") if body else []), text
        assert shown == "" or shown.endswith("\n")
    assert _quote_markdown(None) == ""


def test_a_code_block_holds_its_characters_as_they_stand():
    languages = [("csv", "csv"), ("", ""), (None, ""), (1, "")]
    bodies = [
        (
            [run("**x**", bold=True), {"type": "link", "url": URL, "text": "b"}],
            f"**x**{URL}",
        ),
        ([run("\nif a:\n    b\n")], "if a:\n    b"),
        ([], ""),
        (None, ""),
    ]
    for (language, named), (elements, code) in product(languages, bodies):
        element = holding(
            type="rich_text_preformatted", language=language, elements=elements
        )
        assert _preformatted_markdown(element) == f"```{named}\n{code}\n```\n"


def test_a_code_block_is_fenced_by_more_backticks_than_it_holds():
    for texts in sequences(["a", "`", "```", "````", "\n"], 3):
        code = "".join(texts).strip("\n")
        shown = _preformatted_markdown({"language": "csv", "elements": [run(code)]})
        opening, *held, closing = shown.splitlines()
        fence = opening.removesuffix("csv")
        assert fence == closing == "`" * len(fence), code
        assert len(fence) >= 3, code
        assert fence not in code, code
        assert "\n".join(held) == code


def test_a_fence_goes_around_the_code_and_names_its_language():
    for texts, language in product(
        sequences(["a", " b", "```", "\n"], 3), ("", "python")
    ):
        code = "".join(texts)
        opening, *held, closing = _fenced(code, language).split("\n")
        assert opening == f"{closing}{language}", code
        assert set(closing) == {"`"}
        assert closing not in code
        assert "\n".join(held) == code.strip("\n")


def test_the_longest_backticks_are_the_longest_run_that_fits():
    for texts in sequences(["a", "`", "``", "\n"], 4):
        text = "".join(texts)
        longest = _longest_backticks(text)
        assert "`" * longest in text
        assert "`" * (longest + 1) not in text


def test_inline_code_is_read_back_from_between_its_markers():
    for texts in sequences(["a", "`", "``", " "], 4):
        code = "".join(texts).strip()
        if not code:
            continue
        shown = _code_span(code)
        width = len(shown) - len(shown.lstrip("`"))
        marker, inner = shown[:width], shown[width:-width]
        assert shown == f"{marker}{inner}{marker}"
        # Nothing in the code closes it early or runs into a marker.
        assert marker not in inner, code
        assert not inner.startswith("`"), code
        assert not inner.endswith("`"), code
        # Markdown takes one space off each end where both ends have one.
        padded = inner.startswith(" ") and inner.endswith(" ")
        assert (inner[1:-1] if padded else inner) == code


def test_a_text_is_quoted_line_by_line():
    for texts in sequences(["a", "> b", "", " c"], 3):
        body = "\n".join(texts)
        shown = _quoted(body)
        if not body:
            assert shown == ""
            continue
        assert shown.endswith("\n")
        lines = shown.removesuffix("\n").split("\n")
        assert all(line.startswith("> ") for line in lines), body
        assert "\n".join(line[2:] for line in lines) == body


def test_a_list_or_a_code_block_is_quoted_where_it_has_the_bar():
    for texts in sequences(["- a\n", "```\n", "x\n", "\n"], 3):
        shown = "".join(texts)
        for border in (None, 0):
            assert _bordered(holding(border=border), shown) == shown
        quoted = _bordered({"border": 1}, shown)
        assert [line.removeprefix("> ") for line in quoted.splitlines()] == (
            shown.splitlines() if shown.strip("\n") or len(texts) > 1 else []
        )
    for element, lines in OWN_LINES:
        if isinstance(element, dict) and element.get("type") in (
            "rich_text_list",
            "rich_text_preformatted",
        ):
            shown = _rich_text_markdown([{**element, "border": 1}])
            assert shown.splitlines() == [f"> {line}" for line in lines]


def test_an_element_of_an_unknown_kind_is_read_through_its_fallback_first():
    fallbacks = [
        (section(run("shown", bold=True)), "**shown**\n"),
        (section(run("a\nb\n")), "a\nb\n"),
        ({"type": "rich_text_quote", "elements": [run("q")]}, "> q\n"),
        (
            {"type": "rich_text_preformatted", "elements": [run("x = 1")]},
            "```\nx = 1\n```\n",
        ),
        ({"type": "rich_text_header", "level": 2, "elements": [run("h")]}, "## h\n"),
        (
            {
                "type": "rich_text_list",
                "style": "ordered",
                "elements": [section(run("i"))],
            },
            "1. i\n",
        ),
        (section(), ""),
    ]
    for (fallback, shown), (elements, _) in product(fallbacks, RUNS):
        element = holding(type="callout", fallback=fallback, elements=elements)
        assert _unknown_element_markdown(element) == shown, element
    for (elements, words), fallback in product(RUNS, (None, "x")):
        element = holding(type="callout", fallback=fallback, elements=elements)
        assert _unknown_element_markdown(element) == (f"{words}\n" if words else "")


STYLED = run("shown", bold=True)
# Elements that start on a line of their own, and the lines each reads as.
OWN_LINES: list[tuple[object, list[str]]] = [
    ({"type": "rich_text_quote", "elements": [run("q\nr")]}, ["> q", "> r"]),
    ({"type": "rich_text_quote"}, []),
    (
        {"type": "rich_text_preformatted", "language": "csv", "elements": [run("a,b")]},
        ["```csv", "a,b", "```"],
    ),
    (
        {"type": "rich_text_preformatted", "elements": [run("**x**", bold=True)]},
        ["```", "**x**", "```"],
    ),
    ({"type": "rich_text_header", "level": 2, "elements": [run("h")]}, ["## h"]),
    ({"type": "rich_text_header", "level": 1, "elements": [run(" ")]}, []),
    (
        {"type": "rich_text_list", "style": "bullet", "elements": [section(run("i"))]},
        ["- i"],
    ),
    ({"type": "rich_text_divider"}, ["---"]),
    ({"type": "rich_text_divider", "fallback": None}, ["---"]),
    # Kinds not read by name: through the fallback, else by their own words.
    (
        {
            "type": "rich_text_callout",
            "elements": [run("inner")],
            "fallback": section(STYLED),
        },
        ["**shown**"],
    ),
    (
        {
            "type": "rich_text_callout",
            "fallback": {"type": "rich_text_quote", "elements": [STYLED]},
        },
        ["> **shown**"],
    ),
    ({"type": "rich_text_callout", "elements": [run("a\nb")]}, ["a", "b"]),
    ({"type": "rich_text_callout"}, []),
    ("not an element", []),
]
# Paragraphs, which carry their own line breaks or, before some elements, none.
PARAGRAPHS: list[tuple[object, list[str]]] = [
    (section(run("Steps:")), ["Steps:"]),
    (section(run("line\n")), ["line"]),
    (section(run("para\n\n")), ["para"]),
    (section(), []),
]


def test_an_element_starts_on_a_line_of_its_own_and_a_rule_after_a_blank_one():
    # A rule right under a line would make that line a heading.
    for chosen in sequences([*OWN_LINES, *PARAGRAPHS], 3):
        read_ones = [row for row in chosen if isinstance(row[0], dict)]
        if any(a in PARAGRAPHS and b in PARAGRAPHS for a, b in pairwise(read_ones)):
            continue
        shown = _rich_text_markdown([element for element, _ in chosen])
        read = shown.splitlines()
        assert [line for line in read if line] == [
            line for _, expected in chosen for line in expected
        ], chosen
        for index, line in enumerate(read):
            if line == "---" and index > 0:
                assert read[index - 1] == "", chosen
        if not any(text == section(run("para\n\n")) for text, _ in chosen):
            # No other blank line than those above rules.
            assert read.count("") <= read.count("---"), chosen


def test_paragraphs_next_to_each_other_run_on():
    texts = ["a", "b\n", "\n", " c ", ""]
    for chosen in sequences(texts, 3):
        elements = [section(run(text)) for text in chosen]
        assert _rich_text_markdown(elements) == "".join(chosen)
    for elements in (None, "x", {}):
        assert _rich_text_markdown(elements) == ""


def expected_number(elements, index):
    """The number the first item of a list takes, told from what is above it."""
    _, indent, style, start = elements[index]
    if isinstance(start, int) and not isinstance(start, bool) and start >= 1:
        return start
    for above in reversed(range(index)):
        if elements[above] is None or elements[above][1] < indent:
            break
        if elements[above][1] == indent:
            if elements[above][2] == style:
                items = elements[above][0]
                return expected_number(elements, above) + len(items)
            break
    return 1


def check_list_run(elements):
    """Check lists, each (items, indent, style, start), None being a paragraph."""
    shapes: list[object] = []
    expected: list[str] = []
    for index, element in enumerate(elements):
        if element is None:
            shapes.append(section(run("text\n")))
            expected.append("text")
            continue
        items, indent, style, start = element
        shape: dict[str, object] = {
            "type": "rich_text_list",
            "indent": indent,
            "elements": [section(run(item)) for item in items],
        }
        if style is not None:
            shape["style"] = style
        if start is not None:
            shape["start"] = start
        shapes.append(shape)
        for offset, item in enumerate(items):
            marker = "- "
            if style == "ordered":
                marker = f"{expected_number(elements, index) + offset}. "
            first, *rest = item.split("\n")
            expected.append("    " * indent + marker + first)
            expected += [" " * (4 * indent + len(marker)) + line for line in rest]
    shown = _rich_text_markdown(shapes)
    assert shown == "".join(f"{line}\n" for line in expected), elements


def test_lists_nest_and_count_on_after_what_is_nested_in_them():
    # A nested list is a sibling at a deeper indent. The list after it goes on
    # counting; one after a paragraph, or in another style, starts again.
    items = ["one\ntwo", "x"]
    starting = [
        (items, indent, style, start)
        for indent, style, start in product(
            (0, 1, 2), ("ordered", "bullet"), (None, 1, 10)
        )
    ]
    for elements in sequences([*starting, None], 3):
        check_list_run(elements)
    unstarted = [
        (["i"], i, s, None) for i, s in product((0, 1, 2), ("ordered", "bullet"))
    ]
    for elements in product([*unstarted, None], repeat=5):
        check_list_run(elements)


def test_a_list_counts_from_one_after_anything_but_a_list():
    def ordered(item: str) -> dict:
        return {
            "type": "rich_text_list",
            "style": "ordered",
            "elements": [section(run(item))],
        }

    for element, _ in (*OWN_LINES, *PARAGRAPHS):
        if isinstance(element, dict) and element.get("type") != "rich_text_list":
            shown = _rich_text_markdown([ordered("one"), element, ordered("two")])
            assert shown.startswith("1. one\n"), element
            assert shown.endswith("\n1. two\n"), element
    # What is no element at all is not there to end the list.
    assert _rich_text_markdown([ordered("one"), None, ordered("two")]) == (
        "1. one\n2. two\n"
    )


def test_an_item_of_a_checklist_opens_with_its_box():
    boxes = [(True, "[x] "), (False, "[ ] "), (None, ""), ("true", ""), (1, "")]
    for checked, box in boxes:
        assert _checkbox(holding(checked=checked)) == box
    for style, states in product(
        ("bullet", "ordered"), sequences([True, False, None], 3)
    ):
        items = [
            section(run(f"item {at}\nmore")) | holding(checked=checked)
            for at, checked in enumerate(states)
        ]
        shown, _ = _list_markdown({"style": style, "elements": items}, {})
        # The box is all that a list like this one without boxes lacks.
        plain, _ = _list_markdown(
            {"style": style, "elements": [item | {"checked": None} for item in items]},
            {},
        )
        expected = plain
        for at, checked in enumerate(states):
            box = {True: "[x] ", False: "[ ] ", None: ""}[checked]
            expected = expected.replace(f"item {at}", f"{box}item {at}")
        assert shown == expected, states


def test_what_a_list_says_wrongly_or_not_at_all_reads_as_the_simplest_list():
    # A start that counts nothing starts at one; no style is a bullet.
    for style, start in product(("ordered", "bullet", None), (0, -1, True, "3")):
        check_list_run([(["a", "b"], 0, style, start)])
    for indent in (None, -1, "not a number"):
        shape = {
            "type": "rich_text_list",
            "indent": indent,
            "elements": [section(run("one\ntwo")), "not an item"],
        }
        assert _rich_text_markdown([shape]) == "- one\n  two\n"
    for elements in (None, "x", []):
        shape = {"type": "rich_text_list", "elements": elements}
        assert _rich_text_markdown([shape]) == ""


def test_a_list_starts_where_it_says_if_that_is_a_number_to_count_from():
    for start in (1, 2, 10):
        assert _list_start({"start": start, "offset": start - 1}) == start
    for start in (None, 0, -1, True, False, "3", 1.5):
        assert _list_start(holding(start=start)) is None


def test_a_list_counts_from_its_start_or_on_from_its_level_and_forgets_the_deeper():
    reached = [None, ("ordered", 4), ("bullet", 4)]
    lists = list(product((0, 1, 2), ("ordered", "bullet"), (None, 1, 10), range(3)))
    for levels, (indent, style, start, size) in product(
        product(reached, repeat=3), lists
    ):
        numbering = {at: level for at, level in enumerate(levels) if level is not None}
        before = dict(numbering)
        items = [section(run(f"item {at}")) for at in range(size)]
        element = holding(style=style, indent=indent, start=start, elements=items)

        shown, below = _list_markdown(element, numbering)

        # The number before its first item's.
        ahead = 0
        if start is not None:
            ahead = start - 1
        elif before.get(indent, ("", 0))[0] == style:
            ahead = before[indent][1]
        assert shown.splitlines() == [
            "    " * indent
            + (f"{ahead + at + 1}. " if style == "ordered" else "- ")
            + f"item {at}"
            for at in range(size)
        ]
        assert numbering == before
        assert below == {
            **{at: level for at, level in before.items() if at < indent},
            indent: (style, ahead + size),
        }


def test_a_line_is_broken_only_where_the_last_words_left_one_open():
    for parts in sequences(["a", "b\n", "\n", "c\nd", " "], 3):
        written = "".join(parts)
        broken = written + _line_break(written)
        # The next words start a line, with no blank one put above them.
        *above, line = f"{broken}next".split("\n")
        assert line == "next", parts
        assert above == written.splitlines(), parts


def test_the_lines_of_an_item_start_in_one_column():
    for prefix, texts in product(
        ("- ", "10. ", "    - "), sequences(["a", "", " b"], 3)
    ):
        body = "\n".join(texts)
        shown = _with_prefix(prefix, body)
        assert shown.startswith(prefix)
        assert [line[len(prefix) :] for line in shown.split("\n")] == body.split("\n")
        assert all(
            line[: len(prefix)] == " " * len(prefix) for line in shown.split("\n")[1:]
        )
