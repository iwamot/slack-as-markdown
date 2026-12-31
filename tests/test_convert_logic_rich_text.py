from __future__ import annotations

import pytest
from shapes import bullets, in_fallbacks, numbers, run, section

from slack_as_markdown._convert_logic import (
    _bordered,
    _checkbox,
    _fenced,
    _line_break,
    _list_break,
    _list_indent,
    _list_margin,
    _list_markdown,
    _list_marker,
    _list_start,
    _number_before,
    _paragraph_break,
    _preformatted_markdown,
    _quote_markdown,
    _quoted,
    _rich_header_markdown,
    _rich_text_markdown,
    _unknown_element_markdown,
    _with_prefix,
)

URL = "https://example.com/a_b"

I = section(run("i"))
QUOTE = {"type": "rich_text_quote", "elements": [run("q\nr")]}
CODE = {"type": "rich_text_preformatted", "language": "csv", "elements": [run("a,b")]}
HEADER = {"type": "rich_text_header", "level": 2, "elements": [run("h")]}
DIVIDER = {"type": "rich_text_divider"}
CALLOUT = {"type": "callout", "elements": [run("c")]}


@pytest.mark.parametrize(
    ("elements", "expected"),
    [
        # Paragraphs carry their own line breaks, and run on without one.
        (
            [section(run("a")), section(run("b\n")), section(), section(run("\n c "))],
            "ab\n\n c ",
        ),
        # Anything else starts on a line of its own, and ends that line.
        ([section(run("a")), QUOTE, section(run("b"))], "a\n> q\n> r\n\nb"),
        ([section(run("a")), CODE, section(run("b"))], "a\n```csv\na,b\n```\nb"),
        ([section(run("a")), HEADER, section(run("b"))], "a\n## h\nb"),
        ([section(run("a")), bullets(I), section(run("b"))], "a\n- i\n\nb"),
        ([section(run("a")), CALLOUT, section(run("b"))], "a\nc\nb"),
        (
            [section(run("a\n")), QUOTE, CODE, HEADER, bullets(I), CALLOUT],
            "a\n> q\n> r\n```csv\na,b\n```\n## h\n- i\n\nc\n",
        ),
        # Text right under a list or a quote would be more of it.
        ([QUOTE, CALLOUT], "> q\n> r\n\nc\n"),
        ([bullets(I), section(), section(run("b"))], "- i\n\nb"),
        ([bullets(I), section(run("\nb"))], "- i\n\nb"),
        # A number other than one right under text would be more of the text.
        ([section(run("a\n")), numbers(I, start=5)], "a\n\n5. i\n"),
        ([section(run("a")), numbers(I, start=0)], "a\n\n0. i\n"),
        ([QUOTE, numbers(I, start=5)], "> q\n> r\n\n5. i\n"),
        ([numbers(I), numbers(I, start=5, indent=1)], "1. i\n\n    5. i\n"),
        ([numbers(I, start=5)], "5. i\n"),
        # A rule right under a line would make that line a heading.
        ([section(run("a")), DIVIDER], "a\n\n---\n"),
        ([section(run("a\n")), DIVIDER], "a\n\n---\n"),
        ([section(run("a\n\n")), DIVIDER], "a\n\n---\n"),
        ([DIVIDER, DIVIDER, bullets(I), DIVIDER], "---\n\n---\n- i\n\n---\n"),
        # A list or code in a quote has the quote's bar.
        (
            [bullets(I, border=1), {**CODE, "border": 1}],
            "> - i\n> ```csv\n> a,b\n> ```\n",
        ),
        # A list goes on counting after what is nested in it.
        (
            [
                numbers(I, I, indent=0),
                numbers(I, indent=1),
                bullets(I, indent=2),
                numbers(I, indent=1),
                numbers(I, indent=0),
            ],
            "1. i\n2. i\n    1. i\n        - i\n    2. i\n3. i\n",
        ),
        # A nested list that comes back starts again.
        (
            [numbers(I), numbers(I, indent=1), numbers(I), numbers(I, indent=1)],
            "1. i\n    1. i\n2. i\n    1. i\n",
        ),
        (
            [
                numbers(I),
                numbers(I, indent=2),
                numbers(I, indent=1),
                numbers(I, indent=2),
                numbers(I, indent=1),
            ],
            "1. i\n        1. i\n    1. i\n        1. i\n    2. i\n",
        ),
        # It counts from where it says.
        (
            [numbers(I, start=10, offset=9), bullets(I, indent=1), numbers(I)],
            "10. i\n    - i\n11. i\n",
        ),
        ([numbers(I), numbers(I, start=5)], "1. i\n5. i\n"),
        # Another style at its level ends it.
        ([numbers(I), bullets(I), numbers(I)], "1. i\n- i\n1. i\n"),
        # So does anything that is no list, even where it says nothing.
        (
            [
                numbers(I),
                QUOTE,
                numbers(I),
                CODE,
                numbers(I),
                HEADER,
                numbers(I),
                DIVIDER,
                numbers(I),
                CALLOUT,
                numbers(I),
                section(),
                numbers(I),
            ],
            (
                "1. i\n> q\n> r\n1. i\n```csv\na,b\n```\n1. i\n## h\n1. i\n\n---\n"
                "1. i\n\nc\n1. i\n1. i\n"
            ),
        ),
        # What is no element at all is not there to end it.
        ([numbers(I), None, "x", numbers(I)], "1. i\n2. i\n"),
        ([], ""),
        (None, ""),
        ("x", ""),
        ({}, ""),
    ],
)
def test_rich_text_markdown(elements: object, expected: str):
    assert _rich_text_markdown(elements) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ({"level": 2, "elements": [run("Title")]}, "## Title\n"),
        ({"level": 1, "elements": [run("Title", italic=True)]}, "# *Title*\n"),
        # A heading of Markdown is one line, without spaces around its text.
        ({"elements": [run("\n Title \n")]}, "# Title\n"),
        ({"level": 1, "elements": [run(" ")]}, ""),
        ({"level": 1}, ""),
    ],
)
def test_rich_header_markdown(element: dict, expected: str):
    assert _rich_header_markdown(element) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        # The fallback comes before the element's own words.
        (
            {"elements": [run("own")], "fallback": section(run("shown", bold=True))},
            "**shown**\n",
        ),
        ({"fallback": section(run("\na\nb\n"))}, "a\nb\n"),
        ({"fallback": QUOTE}, "> q\n> r\n"),
        ({"fallback": CODE}, "```csv\na,b\n```\n"),
        ({"fallback": HEADER}, "## h\n"),
        ({"fallback": numbers(I)}, "1. i\n"),
        ({"elements": [run("own")], "fallback": section()}, ""),
        ({"elements": [run("own", bold=True)]}, "**own**\n"),
        ({"elements": [run("own")], "fallback": "x"}, "own\n"),
        ({}, ""),
        # 100 dicts and lists in each other, and 101.
        (in_fallbacks(97, section(run("shown"))), "shown\n"),
        (in_fallbacks(98, section(run("shown"))), ""),
    ],
)
def test_unknown_element_markdown(element: dict, expected: str):
    assert _unknown_element_markdown(element) == expected


@pytest.mark.parametrize(
    ("above", "shown", "expected"),
    [
        ("rich_text_list", "b", "\n"),
        ("rich_text_quote", "b", "\n"),
        ("rich_text_list", "\nb", ""),
        ("rich_text_list", "", ""),
        ("rich_text_section", "b", ""),
        ("rich_text_preformatted", "b", ""),
        ("", "b", ""),
    ],
)
def test_paragraph_break(above: str, shown: str, expected: str):
    assert _paragraph_break(above, shown) == expected


@pytest.mark.parametrize(
    ("element", "numbering", "expected"),
    [
        (numbers(I, start=5), {}, "\n"),
        (numbers(I, start=0), {}, "\n"),
        (numbers(I, start=1), {}, ""),
        (numbers(I), {}, ""),
        (bullets(I, start=5), {}, ""),
        # It goes on with the numbered list at its level, and with no other.
        (numbers(I, start=5), {0: ("ordered", 1)}, ""),
        (numbers(I, start=5), {0: ("bullet", 1)}, "\n"),
        (numbers(I, start=5, indent=1), {0: ("ordered", 1)}, "\n"),
        (numbers(I, start=5, indent=1), {0: ("bullet", 1), 1: ("ordered", 4)}, ""),
        ({}, {}, ""),
    ],
)
def test_list_break(
    element: dict, numbering: dict[int, tuple[str, int]], expected: str
):
    assert _list_break(element, numbering) == expected


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("", ""),
        ("a", "\n"),
        ("a\nb", "\n"),
        ("a ", "\n"),
        ("a\n", ""),
        ("\n", ""),
    ],
)
def test_line_break(written: str, expected: str):
    assert _line_break(written) == expected


@pytest.mark.parametrize(
    ("element", "numbering", "expected"),
    [
        (
            bullets(section(run("one\ntwo\n")), section(run("b", bold=True))),
            {},
            ("- one\n  two\n- **b**\n", {0: ("bullet", 2)}),
        ),
        # The lines of an item start in one column under any marker.
        (
            numbers(section(run("a\nb")), section(run("c\nd")), start=9, indent=1),
            {},
            ("    9. a\n       b\n    10. c\n        d\n", {1: ("ordered", 10)}),
        ),
        # The levels above are kept, its own goes on and the deeper are gone.
        (
            numbers(I, indent=1),
            {0: ("bullet", 1), 1: ("ordered", 4), 2: ("ordered", 7)},
            ("    5. i\n", {0: ("bullet", 1), 1: ("ordered", 5)}),
        ),
        (numbers(I), {0: ("bullet", 4)}, ("1. i\n", {0: ("ordered", 1)})),
        (numbers(I, start=3), {0: ("ordered", 9)}, ("3. i\n", {0: ("ordered", 3)})),
        # What is nested under a longer number is past that number.
        (
            bullets(I, indent=1),
            {0: ("ordered", 100)},
            ("     - i\n", {0: ("ordered", 100), 1: ("bullet", 1)}),
        ),
        # The items of a checklist open with their boxes.
        (
            numbers(
                {**section(run("a\nb")), "checked": True},
                {**section(run("c")), "checked": False},
            ),
            {},
            ("1. [x] a\n   b\n2. [ ] c\n", {0: ("ordered", 2)}),
        ),
        # A list says nothing of its style or items, or says them wrongly.
        (
            {"elements": [I, "not an item", {}]},
            {},
            ("- i\n- \n", {0: ("bullet", 2)}),
        ),
        ({"style": "roman", "elements": [I]}, {}, ("- i\n", {0: ("bullet", 1)})),
        (
            {"style": "ordered", "elements": "x"},
            {0: ("ordered", 2)},
            ("", {0: ("ordered", 2)}),
        ),
    ],
)
def test_list_markdown(
    element: dict,
    numbering: dict[int, tuple[str, int]],
    expected: tuple[str, dict[int, tuple[str, int]]],
):
    assert _list_markdown(element, numbering) == expected


@pytest.mark.parametrize(
    ("style", "number", "expected"),
    [
        ("bullet", 3, "- "),
        ("ordered", 3, "3. "),
        ("ordered", 100, "100. "),
    ],
)
def test_list_marker(style: str, number: int, expected: str):
    assert _list_marker(style, number) == expected


@pytest.mark.parametrize(
    ("indent", "numbering", "expected"),
    [
        (0, {}, 0),
        (0, {0: ("ordered", 100)}, 0),
        (1, {0: ("bullet", 100)}, 4),
        # CommonMark nests what is at least as far in as the text of the item
        # above: 4 columns under `99. `, 5 under `100. `.
        (1, {0: ("ordered", 9)}, 4),
        (1, {0: ("ordered", 99)}, 4),
        (1, {0: ("ordered", 100)}, 5),
        (1, {0: ("ordered", 999_999_999)}, 11),
        (2, {0: ("ordered", 100), 1: ("ordered", 1_000)}, 11),
        (2, {0: ("ordered", 100), 1: ("bullet", 1), 2: ("ordered", 100)}, 9),
        # Slack can skip a level.
        (3, {1: ("ordered", 100)}, 13),
        (2, {}, 8),
    ],
)
def test_list_margin(indent: int, numbering: dict[int, tuple[str, int]], expected: int):
    assert _list_margin(indent, numbering) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ({"indent": 0}, 0),
        ({"indent": 1}, 1),
        ({"indent": 100}, 100),
        ({"indent": 101}, 0),
        ({"indent": 10**400}, 0),
        ({"indent": -1}, 0),
        ({"indent": "1"}, 0),
        ({"indent": 1.0}, 0),
        ({}, 0),
    ],
)
def test_list_indent(element: dict, expected: int):
    assert _list_indent(element) == expected


@pytest.mark.parametrize(
    ("start", "style", "reached", "expected"),
    [
        (None, "ordered", None, 0),
        (None, "ordered", ("ordered", 4), 4),
        (None, "ordered", ("bullet", 4), 0),
        (None, "bullet", ("bullet", 4), 4),
        # What a list says comes before what the one above it reached.
        (10, "ordered", ("ordered", 4), 9),
        (1, "ordered", ("ordered", 4), 0),
        (0, "ordered", ("ordered", 4), -1),
    ],
)
def test_number_before(
    start: int | None, style: str, reached: tuple[str, int] | None, expected: int
):
    assert _number_before(start, style, reached) == expected


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        # As GFM writes the items of a task list.
        ({"checked": True}, "[x] "),
        ({"checked": False}, "[ ] "),
        ({"checked": None}, ""),
        ({"checked": "true"}, ""),
        ({"checked": 1}, ""),
        ({}, ""),
    ],
)
def test_checkbox(item: dict, expected: str):
    assert _checkbox(item) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ({"start": 10, "offset": 9}, 10),
        ({"start": 1}, 1),
        # Slack writes it for a list that begins at 0.
        ({"start": 0}, 0),
        ({"start": -1}, None),
        # CommonMark takes nine digits at most.
        ({"start": 999_999_999}, 999_999_999),
        ({"start": 1_000_000_000}, None),
        ({"start": 10**5000}, None),
        ({"start": True}, None),
        ({"start": "3"}, None),
        ({"start": 1.5}, None),
        ({}, None),
    ],
)
def test_list_start(element: dict, expected: int | None):
    assert _list_start(element) == expected


@pytest.mark.parametrize(
    ("prefix", "body", "expected"),
    [
        ("- ", "a", "- a"),
        ("10. ", "a\n b\n\nc", "10. a\n     b\n    \n    c"),
        ("    - ", "a\nb", "    - a\n      b"),
        ("- ", "", "- "),
    ],
)
def test_with_prefix(prefix: str, body: str, expected: str):
    assert _with_prefix(prefix, body) == expected


@pytest.mark.parametrize(
    ("elements", "expected"),
    [
        ([run("one", bold=True), run("\n\ntwo\n")], "> **one**\n> \n> two\n"),
        ([run("\n")], ""),
        ([], ""),
        (None, ""),
    ],
)
def test_quote_markdown(elements: object, expected: str):
    assert _quote_markdown(elements) == expected


@pytest.mark.parametrize(
    ("element", "shown", "expected"),
    [
        ({"border": 1}, "- a\n- b\n", "> - a\n> - b\n"),
        ({"border": 1}, "```\na\n\nb\n```\n", "> ```\n> a\n> \n> b\n> ```\n"),
        ({"border": 1}, "", ""),
        ({"border": 0}, "- a\n", "- a\n"),
        ({}, "- a\n", "- a\n"),
    ],
)
def test_bordered(element: dict, shown: str, expected: str):
    assert _bordered(element, shown) == expected


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("a", "> a\n"),
        ("a\n\n b\n> c", "> a\n> \n>  b\n> > c\n"),
        ("", ""),
    ],
)
def test_quoted(body: str, expected: str):
    assert _quoted(body) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        (
            {"language": "python", "elements": [run("\nif a:\n    b\n")]},
            "```python\nif a:\n    b\n```\n",
        ),
        # Nothing in code is formatting or a link.
        (
            {
                "elements": [
                    run("**x** ", bold=True),
                    {"type": "link", "url": URL, "text": "b"},
                ]
            },
            f"```\n**x** {URL}\n```\n",
        ),
        ({"language": 1, "elements": [run("```")]}, "````\n```\n````\n"),
        ({}, "```\n\n```\n"),
    ],
)
def test_preformatted_markdown(element: dict, expected: str):
    assert _preformatted_markdown(element) == expected


@pytest.mark.parametrize(
    ("code", "language", "expected"),
    [
        ("a", "", "```\na\n```"),
        ("\n\n  a\n\nb \n", "csv", "```csv\n  a\n\nb \n```"),
        # CommonMark ends a fence at one as long as what opened it.
        ("a``b", "", "```\na``b\n```"),
        ("a\n```\nb", "", "````\na\n```\nb\n````"),
        ("`````", "csv", "``````csv\n`````\n``````"),
        ("", "", "```\n\n```"),
    ],
)
def test_fenced(code: str, language: str, expected: str):
    assert _fenced(code, language) == expected
