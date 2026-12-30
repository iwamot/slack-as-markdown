from __future__ import annotations

import pytest
from shapes import in_carousels, mrkdwn, plain, rich, run, section

from slack_as_markdown._convert_logic import (
    _actions_markdown,
    _block_markdown,
    _card_markdown,
    _cell_markdown,
    _chart_heading,
    _chart_markdown,
    _container_markdown,
    _context_markdown,
    _data_table_markdown,
    _dicts,
    _drawn,
    _header_markdown,
    _heading,
    _image_markdown,
    _input_markdown,
    _is_nested_too_deep,
    _kind_of_block_markdown,
    _layout_markdown,
    _section_markdown,
    _segments_markdown,
    _series_markdown,
    _series_points,
    _table_markdown,
    _task_markdown,
    _tasks_markdown,
    _text_object_markdown,
    _unknown_block_markdown,
    _video_markdown,
    _widget_label,
    _widget_markdown,
    blocks_as_markdown,
)

URL = "https://example.com/a.png"
PAGE = "https://example.com/watch"
EMBED = "https://example.com/embed"

BUTTON = {"type": "button", "text": plain("Publish")}
MENU = {"type": "static_select", "placeholder": plain("Pick a branch")}
IMAGE = {"type": "image", "image_url": URL, "alt_text": "A"}
DIVIDER = {"type": "divider"}
CARD = {"type": "card", "title": plain("First")}
SECTION = {"type": "section", "text": mrkdwn("*in*")}


def raw(text: str) -> dict:
    return {"type": "raw_text", "text": text}


@pytest.mark.parametrize(
    ("blocks", "expected"),
    [
        (
            [{"type": "header", "text": plain("Title")}, SECTION, DIVIDER],
            "# Title\n\n**in**\n\n---",
        ),
        # The newlines around a block are not the message's.
        (
            [
                rich(section(run("\nsaid\n"))),
                {"type": "markdown", "text": "a\n\n*b*\n"},
                SECTION,
            ],
            "said\n\na\n\n*b*\n\n**in**",
        ),
        # What says nothing leaves no gap.
        (
            [rich(), SECTION, {"type": "file"}, "not a block", None, DIVIDER],
            "**in**\n\n---",
        ),
        ([rich(section(run("\n"))), DIVIDER], "---"),
        # A block nested too deep takes nothing else with it.
        (
            [SECTION, in_carousels(50, DIVIDER), DIVIDER],
            "**in**\n\n---",
        ),
        ([], ""),
        (None, ""),
        ("x", ""),
        ({}, ""),
    ],
)
def test_blocks_as_markdown(blocks: object, expected: str):
    assert blocks_as_markdown(blocks) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (DIVIDER, "---"),
        # 99 dicts and lists in each other, and 101.
        (in_carousels(49, DIVIDER), "---"),
        (in_carousels(50, DIVIDER), ""),
        ({}, ""),
        ("not a block", ""),
        (None, ""),
    ],
)
def test_block_markdown(block: object, expected: str):
    assert _block_markdown(block) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("text", False),
        (None, False),
        ({}, False),
        (SECTION, False),
        # A carousel is a dict and a list, and a divider is a dict.
        (in_carousels(49, {"type": "section", "text": plain("a")}), False),
        (in_carousels(50, DIVIDER), True),
        # The deepest counts, wherever it is.
        ({"a": [], "b": in_carousels(49, DIVIDER)}, False),
        ({"a": [], "b": [in_carousels(49, DIVIDER)], "c": {}}, True),
        ([DIVIDER, in_carousels(49, DIVIDER)], False),
        ([DIVIDER, [in_carousels(49, DIVIDER)], DIVIDER], True),
        # Many side by side are not deep.
        ([DIVIDER] * 1_000, False),
    ],
)
def test_is_nested_too_deep(value: object, expected: bool):
    assert _is_nested_too_deep(value) is expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        ({"type": "header", "level": 2, "text": plain("Title")}, "## Title"),
        (rich(section(run("\nsaid\n"))), "\nsaid\n"),
        ({"type": "table", "rows": [[raw("a")]]}, "| a |\n| --- |"),
        (
            {"type": "data_table", "caption": "c", "rows": [[raw("a")]]},
            "**c**\n\n| a |\n| --- |",
        ),
        (
            {
                "type": "data_visualization",
                "chart": {"type": "pie", "segments": [{"label": "a", "value": 1}]},
            },
            "[pie chart]\n\n- a: 1",
        ),
        (DIVIDER, "---"),
        # Markdown is what it is already.
        (
            {"type": "markdown", "text": "Deploy to **prod**?\n\n*b* &lt;\n"},
            "Deploy to **prod**?\n\n*b* &lt;\n",
        ),
        ({"type": "markdown"}, ""),
        ({"type": "markdown", "text": 1}, ""),
        ({"type": "section", "text": mrkdwn("to *prod*?")}, "to **prod**?"),
        (IMAGE, f"![A]({URL})"),
        ({"type": "video", "title": plain("Demo")}, "[video: Demo]"),
        ({"type": "context", "elements": [plain("answered")]}, "[context: answered]"),
        # The plan's own title is Slack's word, in the reader's language.
        (
            {"type": "plan", "title": "確認完了", "tasks": [{"title": "Using search"}]},
            "[task: Using search]",
        ),
        ({"type": "task_card", "title": "Using search"}, "[task: Using search]"),
        ({"type": "actions", "elements": [BUTTON]}, "[buttons: Publish]"),
        ({"type": "input", "label": plain("Why not")}, "[input: Why not]"),
        ({"type": "container", "title": plain("Build")}, "Build"),
        ({"type": "layout", "label": "Grid", "is_label_visible": True}, "**Grid**"),
        (CARD, "First"),
        ({"type": "carousel", "elements": [CARD, CARD]}, "First\n\nFirst"),
        # A file is a reference that carries nothing.
        ({"type": "file", "external_id": "F1", "source": "remote"}, ""),
        # A kind Slack adds later, or none.
        ({"type": "callout", "text": plain("new")}, "new"),
        ({"text": plain("new")}, "new"),
        ({"type": ["header"], "text": plain("new")}, "new"),
    ],
)
def test_kind_of_block_markdown(block: dict, expected: str):
    assert _kind_of_block_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "type": "callout",
                "text": mrkdwn("*a*"),
                "elements": [plain("*b*"), IMAGE, "x", mrkdwn("_c_")],
            },
            "**a**\n*b*\n*c*",
        ),
        ({"type": "callout", "elements": [plain("b")]}, "b"),
        ({"type": "callout", "text": "a string", "elements": "x"}, ""),
        ({"type": "callout"}, ""),
    ],
)
def test_unknown_block_markdown(block: dict, expected: str):
    assert _unknown_block_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        ({"text": plain("Title")}, "# Title"),
        ({"text": plain("Title"), "level": 3}, "### Title"),
        # The text of a header is plain, whatever is in it.
        ({"text": plain("a *b* c"), "level": 1}, "# a *b* c"),
        ({"text": plain(""), "level": 2}, ""),
        ({"text": {"type": "plain_text"}, "level": 2}, ""),
        ({"text": {"type": "plain_text", "text": 1}}, ""),
        ({"text": "a string"}, ""),
        ({"level": 2}, ""),
    ],
)
def test_header_markdown(block: dict, expected: str):
    assert _header_markdown(block) == expected


@pytest.mark.parametrize(
    ("title", "level", "expected"),
    [
        ("Title", 1, "# Title"),
        ("# of runs", 2, "## # of runs"),
        ("Title", 6, "###### Title"),
        # Markdown has six levels.
        ("Title", 0, "# Title"),
        ("Title", 7, "# Title"),
        ("Title", -1, "# Title"),
        ("Title", None, "# Title"),
        ("Title", "2", "# Title"),
        ("Title", 2.0, "# Title"),
    ],
)
def test_heading(title: str, level: object, expected: str):
    assert _heading(title, level) == expected


@pytest.mark.parametrize(
    ("elements", "expected"),
    [
        ([plain("answered *by*")], "[context: answered *by*]"),
        # One note, however many elements it is made of.
        (
            [mrkdwn("*Welt*"), IMAGE, plain(""), "x", mrkdwn("<@U1>")],
            "[context: **Welt** <@U1>]",
        ),
        ([plain("")], ""),
        ([], ""),
        (None, ""),
    ],
)
def test_context_markdown(elements: object, expected: str):
    assert _context_markdown(elements) == expected


@pytest.mark.parametrize(
    ("text_object", "expected"),
    [
        (plain("a *b* &lt; c"), "a *b* &lt; c"),
        (mrkdwn("*Build* _failed_\n2 &lt; 3"), "**Build** *failed*\n2 < 3"),
        (mrkdwn(f"<{PAGE}|the docs>"), f"[the docs]({PAGE})"),
        # Without a type it is nothing that says it is mrkdwn.
        ({"text": "*a*"}, "*a*"),
        (plain(""), ""),
        (mrkdwn(""), ""),
        ({"type": "mrkdwn"}, ""),
        ({"type": "mrkdwn", "text": 1}, ""),
        ({}, ""),
        ("not a text object", ""),
        (None, ""),
    ],
)
def test_text_object_markdown(text_object: object, expected: str):
    assert _text_object_markdown(text_object) == expected


@pytest.mark.parametrize(
    ("elements", "expected"),
    [
        ([BUTTON], "[buttons: Publish]"),
        # The buttons are one choice, wherever they stand among the others.
        (
            [
                MENU,
                BUTTON,
                IMAGE,
                {"type": "button", "text": mrkdwn("*Go*")},
                {"type": "button", "text": "Re-run"},
            ],
            f"[buttons: Publish | **Go** | Re-run]\n[menu: Pick a branch]\n![A]({URL})",
        ),
        ([MENU], "[menu: Pick a branch]"),
        ([{"type": "button"}, {"type": "overflow"}, "x"], ""),
        ([], ""),
        (None, ""),
    ],
)
def test_actions_markdown(elements: object, expected: str):
    assert _actions_markdown(elements) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        (BUTTON, "[buttons: Publish]"),
        (MENU, "[menu: Pick a branch]"),
        (IMAGE, f"![A]({URL})"),
        ({"type": "button"}, ""),
        ({"type": "overflow", "options": []}, ""),
        ("not an element", ""),
        (None, ""),
    ],
)
def test_widget_markdown(element: object, expected: str):
    assert _widget_markdown(element) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        ({"label": plain("Why not")}, "[input: Why not]"),
        # The label is drawn above what the field prompts for.
        (
            {"label": plain("Why"), "element": {"placeholder": plain("Say why")}},
            "[input: Why]",
        ),
        (
            {"label": plain(""), "element": {"placeholder": plain("Say why")}},
            "[input: Say why]",
        ),
        ({"element": {"type": "plain_text_input"}}, ""),
        ({"element": "x"}, ""),
        ({}, ""),
    ],
)
def test_input_markdown(block: dict, expected: str):
    assert _input_markdown(block) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ({"text": plain("Go"), "placeholder": plain("Pick")}, "Go"),
        # An attachment's own button names itself in a string, in mrkdwn.
        ({"text": "Re-run *all*", "placeholder": plain("Pick")}, "Re-run **all**"),
        ({"text": "", "placeholder": plain("Pick")}, "Pick"),
        ({"text": plain(""), "placeholder": plain("Pick")}, "Pick"),
        ({"placeholder": plain("Pick")}, "Pick"),
        ({"text": 1, "placeholder": "Pick"}, ""),
        ({}, ""),
    ],
)
def test_widget_label(element: dict, expected: str):
    assert _widget_label(element) == expected


@pytest.mark.parametrize(
    ("tasks", "expected"),
    [
        (
            [
                {"title": "Using search", "status": "complete"},
                {"status": "complete"},
                "not a task",
                {"title": "Using a_tool", "status": "error"},
            ],
            "[task: Using search]\n[task: Using a_tool — error]",
        ),
        ([], ""),
        (None, ""),
    ],
)
def test_tasks_markdown(tasks: object, expected: str):
    assert _tasks_markdown(tasks) == expected


@pytest.mark.parametrize(
    ("task", "expected"),
    [
        # Slack's four statuses.
        ({"title": "Search", "status": "pending"}, "[task: Search — pending]"),
        (
            {"title": "*Search*", "status": "in_progress", "task_id": "call_1"},
            "[task: *Search* — in progress]",
        ),
        ({"title": "Using a_tool", "status": "complete"}, "[task: Using a_tool]"),
        ({"title": "Using a_tool", "status": "error"}, "[task: Using a_tool — error]"),
        ({"title": "Search"}, "[task: Search]"),
        ({"title": "Search", "status": ""}, "[task: Search]"),
        ({"title": "Search", "status": 1}, "[task: Search]"),
        ({"title": "", "status": "error"}, ""),
        ({"title": plain("Search")}, ""),
        ({"status": "complete"}, ""),
        ("not a task", ""),
        (None, ""),
    ],
)
def test_task_markdown(task: object, expected: str):
    assert _task_markdown(task) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "text": mrkdwn("*Deploy*"),
                "fields": [mrkdwn("*Branch*\nmain"), plain(""), "x", plain("*b*")],
                "accessory": BUTTON,
            },
            "**Deploy**\n**Branch**\nmain\n*b*\n[buttons: Publish]",
        ),
        ({"text": plain("a")}, "a"),
        ({"fields": [plain("a")]}, "a"),
        ({"accessory": IMAGE}, f"![A]({URL})"),
        ({"text": "a string", "fields": "x", "accessory": "x"}, ""),
        ({}, ""),
    ],
)
def test_section_markdown(block: dict, expected: str):
    assert _section_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "title": plain("Build"),
                "subtitle": mrkdwn("*main*"),
                "child_blocks": [SECTION, DIVIDER],
            },
            "Build\n**main**\n\n**in**\n\n---",
        ),
        # The rich title is drawn in place of the plain one.
        (
            {
                "title": plain("Build"),
                "rich_text_title": rich(section(run("Rich", bold=True), run("\n"))),
            },
            "**Rich**",
        ),
        ({"title": plain("Build"), "rich_text_title": rich()}, "Build"),
        ({"subtitle": plain("main")}, "main"),
        ({"child_blocks": [DIVIDER]}, "---"),
        ({"title": "a string", "child_blocks": "x"}, ""),
        ({}, ""),
    ],
)
def test_container_markdown(block: dict, expected: str):
    assert _container_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "label": "A *b*",
                "is_label_visible": True,
                "rows": [
                    {"items": [{"block": SECTION, "width": "wide"}, {"block": CARD}]},
                    {"items": [{"block": DIVIDER}]},
                ],
                "fallback": [{"type": "section", "text": plain("in short")}],
            },
            "**A *b***\n\n**in**\n\nFirst\n\n---",
        ),
        # The label is drawn where the sender asked for it alone.
        ({"label": "A", "rows": [{"items": [{"block": DIVIDER}]}]}, "---"),
        ({"label": "A", "is_label_visible": False}, ""),
        ({"label": "A", "is_label_visible": "true"}, ""),
        ({"label": "A", "is_label_visible": True}, "**A**"),
        ({"label": "", "is_label_visible": True}, ""),
        ({"label": 1, "is_label_visible": True}, ""),
        # The fallback is for a grid that says nothing.
        (
            {"rows": [{"items": [{"block": rich()}]}], "fallback": [SECTION]},
            "**in**",
        ),
        ({"rows": "x", "fallback": [SECTION]}, "**in**"),
        ({"rows": ["not a row", {}, {"items": "x"}, {"items": ["x", {}]}]}, ""),
        ({}, ""),
    ],
)
def test_layout_markdown(block: dict, expected: str):
    assert _layout_markdown(block) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ([{}, "x", {"a": 1}, None, [{"b": 1}]], [{}, {"a": 1}]),
        ([], []),
        ({"a": 1}, []),
        ("x", []),
        (None, []),
    ],
)
def test_dicts(value: object, expected: list[dict]):
    assert _dicts(value) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "hero_image": IMAGE,
                "title": mrkdwn("*Title*"),
                "subtitle": plain("Subtitle"),
                "body": mrkdwn("_Body_"),
                "subtext": plain("Subtext"),
                "actions": [BUTTON],
            },
            f"![A]({URL})\n**Title**\nSubtitle\n*Body*\nSubtext\n[buttons: Publish]",
        ),
        ({"title": plain("Title"), "subtext": plain("Subtext")}, "Title\nSubtext"),
        ({"hero_image": "x", "title": "x", "actions": "x"}, ""),
        ({}, ""),
    ],
)
def test_card_markdown(block: dict, expected: str):
    assert _card_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {"title": plain("Latency"), "alt_text": "p99", "image_url": URL},
            f"Latency\n![p99]({URL})",
        ),
        ({"image_url": URL}, f"![]({URL})"),
        ({"image_url": URL, "alt_text": 1}, f"![]({URL})"),
        # One held in Slack has a URL that needs the workspace's credentials.
        (
            {"slack_file": {"url": "https://files.slack.com/a"}, "alt_text": "p99"},
            "[image: p99]",
        ),
        ({"image_url": "", "alt_text": "p99"}, "[image: p99]"),
        ({"image_url": 1, "alt_text": "p99"}, "[image: p99]"),
        ({"title": plain("Latency"), "alt_text": ""}, "Latency"),
        ({}, ""),
    ],
)
def test_image_markdown(block: dict, expected: str):
    assert _image_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "title": plain("Demo"),
                "title_url": PAGE,
                "video_url": EMBED,
                "description": plain("How it works"),
                "alt_text": "demo",
            },
            f"[video: Demo]({PAGE})\nHow it works",
        ),
        # The page is optional, the video to embed is not.
        ({"title": plain("Demo"), "video_url": EMBED}, f"[video: Demo]({EMBED})"),
        ({"title_url": "", "video_url": EMBED}, f"[video: video]({EMBED})"),
        ({"title": plain("Demo"), "video_url": 1}, "[video: Demo]"),
        ({}, "[video: video]"),
    ],
)
def test_video_markdown(block: dict, expected: str):
    assert _video_markdown(block) == expected


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        (
            [[raw("a"), raw("b")], [raw("1"), rich(section(run("2", bold=True)))]],
            "| a | b |\n| --- | --- |\n| 1 | **2** |",
        ),
        ([[raw("a")]], "| a |\n| --- |"),
        # The header is the first row there is, and says how wide the table is.
        (
            [[], "not a row", [raw("a"), raw("b")], [], [raw("1")]],
            "| a | b |\n| --- | --- |\n| 1 |",
        ),
        # A cell that says nothing keeps its place.
        (
            [["not a cell", raw("b")], [raw("1"), raw("")]],
            "|  | b |\n| --- | --- |\n| 1 |  |",
        ),
        ([[], "not a row"], ""),
        ([], ""),
        (None, ""),
    ],
)
def test_table_markdown(rows: object, expected: str):
    assert _table_markdown(rows) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {"caption": "A *Table*", "rows": [[raw("Name")], [raw("x")]]},
            "**A *Table***\n\n| Name |\n| --- |\n| x |",
        ),
        ({"caption": "", "rows": [[raw("Name")]]}, "| Name |\n| --- |"),
        ({"caption": 1, "rows": [[raw("Name")]]}, "| Name |\n| --- |"),
        ({"caption": "A", "rows": []}, "**A**"),
        ({}, ""),
    ],
)
def test_data_table_markdown(block: dict, expected: str):
    assert _data_table_markdown(block) == expected


@pytest.mark.parametrize(
    ("block", "expected"),
    [
        (
            {
                "title": "Candy",
                "chart": {
                    "type": "pie",
                    "segments": [{"label": "Kit Kat", "value": 45}],
                },
            },
            "[pie chart: Candy]\n\n- Kit Kat: 45",
        ),
        (
            {
                "title": "Latency",
                "chart": {
                    "type": "line",
                    "series": [{"name": "p50", "data": [{"label": "Mon", "value": 1}]}],
                    "axis_config": {
                        "categories": ["Mon"],
                        "x_label": "Day",
                        "y_label": "ms",
                    },
                },
            },
            (
                "[line chart: Latency]\n[y-axis: ms]\n\n"
                "| Day | p50 |\n| --- | --- |\n| Mon | 1 |"
            ),
        ),
        # What the chart is called says nothing without its numbers.
        ({"title": "Candy", "chart": {"type": "pie", "segments": []}}, ""),
        ({"title": "Latency", "chart": {"type": "bar", "axis_config": "x"}}, ""),
        ({"title": "Latency", "chart": "x"}, ""),
        ({"title": "Latency"}, ""),
    ],
)
def test_chart_markdown(block: dict, expected: str):
    assert _chart_markdown(block) == expected


@pytest.mark.parametrize(
    ("kind", "title", "y_label", "expected"),
    [
        ("bar", "My *t*", "ms", "[bar chart: My *t*]\n[y-axis: ms]"),
        ("area", "", "ms", "[area chart]\n[y-axis: ms]"),
        ("line", "My", "", "[line chart: My]"),
        ("", "My", "", "[chart: My]"),
        ("", "", "", "[chart]"),
    ],
)
def test_chart_heading(kind: str, title: str, y_label: str, expected: str):
    assert _chart_heading(kind, title, y_label) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Mon", "Mon"),
        ("", ""),
        (0, "0"),
        (-2.5, "-2.5"),
        # Python writes no whole number of more than 4,300 digits.
        pytest.param(10**5000, "", id="5001 digits"),
        (None, ""),
        (["Mon"], ""),
        ({"text": "Mon"}, ""),
    ],
)
def test_drawn(value: object, expected: str):
    assert _drawn(value) == expected


@pytest.mark.parametrize(
    ("segments", "expected"),
    [
        (
            [{"label": "Kit Kat", "value": 45}, "x", {"label": "Twix", "value": 0.5}],
            "- Kit Kat: 45\n- Twix: 0.5",
        ),
        ([{"label": ["Kit Kat"]}], "- : "),
        ([], ""),
        (None, ""),
    ],
)
def test_segments_markdown(segments: object, expected: str):
    assert _segments_markdown(segments) == expected


@pytest.mark.parametrize(
    ("series", "axis", "expected"),
    [
        # A point stands in the row of its category, wherever it is in its series.
        (
            [
                {
                    "name": "p50",
                    "data": [
                        {"label": "Mon", "value": 10},
                        {"label": "Tue", "value": 0},
                    ],
                },
                {
                    "name": "p|99",
                    "data": [
                        {"label": "Tue", "value": -2.5},
                        {"label": "Mon", "value": 80},
                    ],
                },
            ],
            {"categories": ["Mon", "Tue"], "x_label": "Day"},
            (
                "| Day | p50 | p\\|99 |\n| --- | --- | --- |\n"
                "| Mon | 10 | 80 |\n| Tue | 0 | -2.5 |"
            ),
        ),
        # The rows are the axis's: a category without a point has a blank one,
        # and a point of no category has none.
        (
            [{"name": "p50", "data": [{"label": "Wed", "value": 1}]}],
            {"categories": ["Mon"]},
            "|  | p50 |\n| --- | --- |\n| Mon |  |",
        ),
        (
            [{"name": [], "data": "x"}],
            {"categories": [None, 1], "x_label": {}},
            "|  |  |\n| --- | --- |\n|  |  |\n| 1 |  |",
        ),
        ([{"name": "p50", "data": [{"label": "Mon", "value": 10}]}], {}, ""),
        ([{"name": "p50"}], {"categories": "Mon"}, ""),
        ([], {"categories": ["Mon"]}, ""),
        (None, {"categories": ["Mon"]}, ""),
    ],
)
def test_series_markdown(series: object, axis: dict, expected: str):
    assert _series_markdown(series, axis) == expected


@pytest.mark.parametrize(
    ("series", "expected"),
    [
        (
            [
                {
                    "name": "p50",
                    "data": [{"label": "Mon", "value": 10}, {"label": 2, "value": 0.5}],
                },
                "x",
                {"name": "p99", "data": []},
            ],
            [("p50", {"Mon": "10", "2": "0.5"}), ("p99", {})],
        ),
        (
            [{"data": [{"label": ["Mon"], "value": None}, "x"]}],
            [("", {"": ""})],
        ),
        ([{"name": "p50", "data": "x"}], [("p50", {})]),
        (None, []),
    ],
)
def test_series_points(series: object, expected: list[tuple[str, dict[str, str]]]):
    assert _series_points(series) == expected


@pytest.mark.parametrize(
    ("cell", "expected"),
    [
        (raw("*Count*"), "*Count*"),
        ({"type": "raw_number", "value": 1200, "text": "1,200"}, "1,200"),
        # GFM ends a cell at a pipe and a row at the end of the line.
        (raw("Item|name"), "Item\\|name"),
        (raw(" one\ntwo\n"), "one two"),
        (rich(section(run("a|b", bold=True), run("\nc"))), "**a\\|b** c"),
        (
            {"type": "action_cell", "element": BUTTON, "fallback": plain("Open")},
            "[buttons: Publish]",
        ),
        ({"type": "action_cell"}, ""),
        (rich(), ""),
        ({}, ""),
        ("not a cell", ""),
    ],
)
def test_cell_markdown(cell: object, expected: str):
    assert _cell_markdown(cell) == expected
