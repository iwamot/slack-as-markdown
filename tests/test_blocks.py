from __future__ import annotations

from itertools import permutations, product

from shapes import (
    FEW_TEXTS,
    HEADING_LEVELS,
    SILENT,
    TEXTS,
    holding,
    lines,
    mrkdwn,
    paragraphs,
    plain,
    rich,
    run,
    section,
    sequences,
)

from slack_as_markdown._convert import (
    _actions_markdown,
    _block_markdown,
    _card_markdown,
    _cell_markdown,
    _chart_markdown,
    _container_markdown,
    _context_markdown,
    _data_table_markdown,
    _dicts,
    _header_markdown,
    _heading,
    _image_markdown,
    _input_markdown,
    _layout_markdown,
    _section_markdown,
    _segments_markdown,
    _series_markdown,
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

BUTTON = {"type": "button", "text": plain("Publish")}
# Widgets that are not buttons, each with what it is named as on its own.
MENUS: list[tuple[object, str]] = [
    (
        {"type": "static_select", "placeholder": plain("Pick a branch")},
        "[menu: Pick a branch]",
    ),
    ({"type": "overflow"}, ""),
    (
        {"type": "image", "image_url": URL, "alt_text": "the favicon"},
        f"![the favicon]({URL})",
    ),
    ("not an element", ""),
    (None, ""),
]
# Buttons, each with its label.
BUTTONS: list[tuple[object, str]] = [
    (BUTTON, "Publish"),
    ({"type": "button", "text": mrkdwn("*Go*")}, "**Go**"),
    # An attachment's own button names itself in a string.
    ({"type": "button", "text": "Re-run *all*"}, "Re-run **all**"),
    ({"type": "button"}, ""),
]


def test_buttons_are_offered_together_above_the_other_widgets():
    for chosen in sequences([*BUTTONS, *MENUS], 3):
        labels = [label for row in chosen if row in BUTTONS for label in [row[1]]]
        offered = " | ".join(filter(None, labels))
        assert _actions_markdown([widget for widget, _ in chosen]) == lines(
            [
                f"[buttons: {offered}]" if offered else "",
                *(shown for widget, shown in chosen if (widget, shown) in MENUS),
            ]
        ), chosen
    for elements in (None, "x"):
        assert _actions_markdown(elements) == ""


def test_a_widget_on_its_own_is_named_as_what_it_is():
    for button, label in BUTTONS:
        assert _widget_markdown(button) == (f"[buttons: {label}]" if label else "")
    for widget, shown in MENUS:
        assert _widget_markdown(widget) == shown


def test_a_widget_is_labelled_by_its_text_or_by_what_it_prompts_for():
    objects = [row for row in TEXTS if not isinstance(row[0], str)]
    strings = [("Re-run *all*", "Re-run **all**"), ("", ""), *objects]
    for (text, shown), (prompt, prompted) in product(strings, TEXTS):
        element = holding(type="static_select", text=text, placeholder=prompt)
        assert _widget_label(element) == (shown or prompted), element


def test_a_text_object_is_read_as_mrkdwn_only_where_it_says_it_is():
    for text_object, shown in TEXTS:
        assert _text_object_markdown(text_object) == shown, text_object


ACCESSORIES = [
    *((button, f"[buttons: {label}]" if label else "") for button, label in BUTTONS),
    *MENUS,
]


def test_a_section_is_its_text_its_fields_and_its_widget_each_on_a_line():
    for (text, shown), fields, (widget, named) in product(
        TEXTS, sequences(TEXTS, 2), ACCESSORIES
    ):
        block = holding(
            type="section",
            text=text,
            fields=[field for field, _ in fields],
            accessory=widget,
        )
        assert _section_markdown(block) == lines(
            [shown, *(value for _, value in fields), named]
        ), block
    assert _section_markdown({"type": "section", "fields": "x"}) == ""


def test_a_block_of_an_unknown_kind_is_read_for_the_texts_it_holds():
    held = [*TEXTS, ({"type": "image", "image_url": URL}, "")]
    for (text, shown), elements in product(TEXTS, sequences(held, 2)):
        block = holding(
            type="callout", text=text, elements=[element for element, _ in elements]
        )
        assert _unknown_block_markdown(block) == lines(
            [shown, *(value for _, value in elements)]
        ), block
    for block in (
        {"type": "callout"},
        {"type": "callout", "elements": "x"},
        {"type": "file", "external_id": "F1"},
    ):
        assert _unknown_block_markdown(block) == ""


def test_a_context_is_one_note_and_not_words_of_the_sender():
    for elements in sequences(TEXTS, 3):
        said = " ".join(shown for _, shown in elements if shown)
        expected = f"[context: {said}]" if said else ""
        assert _context_markdown([element for element, _ in elements]) == expected
    assert _context_markdown(None) == ""


def test_an_input_is_named_by_its_label_or_by_what_it_prompts_for():
    for (label, shown), (prompt, prompted) in product(TEXTS, TEXTS):
        element = holding(type="plain_text_input", placeholder=prompt)
        block = holding(type="input", label=label, element=element)
        name = shown or prompted
        assert _input_markdown(block) == (f"[input: {name}]" if name else "")
        bare = holding(type="input", label=label)
        assert _input_markdown(bare) == (f"[input: {shown}]" if shown else "")


# Tasks, each with what it reads as: a title as it stands, and how it ended
# unless that is as it should.
TASKS: list[tuple[object, str]] = [
    ({"title": "Using a_tool", "status": "complete"}, "[task: Using a_tool]"),
    ({"title": "Using a_tool", "status": "error"}, "[task: Using a_tool — error]"),
    (
        {"title": "*Search*", "status": "in_progress", "task_id": "call_1"},
        "[task: *Search* — in progress]",
    ),
    ({"title": "Search", "status": None}, "[task: Search]"),
    ({"title": "Search", "status": ""}, "[task: Search]"),
    ({"title": "Search"}, "[task: Search]"),
    ({"title": "", "status": "error"}, ""),
    ({"status": "complete"}, ""),
]


def test_a_task_is_named_with_how_it_ended():
    for task, shown in [*TASKS, ("not a task", ""), (None, "")]:
        assert _task_markdown(task) == shown, task


def test_tasks_are_named_in_order_each_on_a_line():
    for chosen in sequences([*TASKS, ("not a task", "")], 3):
        assert _tasks_markdown([task for task, _ in chosen]) == lines(
            shown for _, shown in chosen
        )
    assert _tasks_markdown(None) == ""


def test_an_image_travels_with_its_url_or_is_named():
    for (title, shown), alt, url in product(
        TEXTS, (None, "", "p99 latency", 1), (None, "", URL, 1)
    ):
        block = holding(
            type="image",
            title=title,
            alt_text=alt,
            image_url=url,
            slack_file={"id": "F1"},
        )
        said = alt if isinstance(alt, str) else ""
        picture = f"[image: {said}]" if said else ""
        if url == URL:
            picture = f"![{said}]({URL})"
        assert _image_markdown(block) == lines([shown, picture]), block


def test_a_video_is_named_linked_and_described():
    watch, embed = "https://example.com/watch", "https://example.com/embed"
    for (title, named), (description, said), (page, video, link) in product(
        TEXTS,
        TEXTS,
        [
            (watch, embed, f"({watch})"),
            (watch, None, f"({watch})"),
            (None, embed, f"({embed})"),
            ("", embed, f"({embed})"),
            (None, None, ""),
        ],
    ):
        block = holding(
            type="video",
            title=title,
            description=description,
            title_url=page,
            video_url=video,
            alt_text="demo",
        )
        assert _video_markdown(block) == lines(
            [f"[video: {named or 'video'}]{link}", said]
        ), block


# Cells, each with the one line it reads as.
CELLS: list[tuple[object, str]] = [
    ({"type": "raw_text", "text": "Item|name"}, "Item\\|name"),
    ({"type": "raw_text", "text": "*Count*"}, "*Count*"),
    ({"type": "raw_number", "value": 1200, "text": "1,200"}, "1,200"),
    ({"type": "raw_text", "text": " one\ntwo\n"}, "one two"),
    (rich(section(run("a|b", bold=True))), "**a\\|b**"),
    (rich(section(run("one\ntwo"))), "one two"),
    (
        {"type": "action_cell", "element": BUTTON, "fallback": plain("Open")},
        "[buttons: Publish]",
    ),
    ({"type": "action_cell", "fallback": None}, ""),
    (rich(), ""),
    ("not a cell", ""),
]


def test_a_cell_is_one_line_with_its_pipes_escaped():
    for cell, shown in CELLS:
        assert _cell_markdown(cell) == shown, cell


# Tables of cells, with a row of each number of cells and rows that hold none.
ROWS = [
    *([cell] for cell in CELLS),
    *([first, second] for first, second in product(CELLS[:4], CELLS[4:])),
    [],
]


def test_a_table_is_written_row_by_row_with_the_first_as_its_header():
    for table in [*sequences(ROWS, 2), [[], *ROWS], ROWS]:
        shown = [f"| {' | '.join(text for _, text in row)} |" for row in table if row]
        if shown:
            width = len(next(row for row in table if row))
            shown.insert(1, f"|{' --- |' * width}")
        rows = [[cell for cell, _ in row] for row in table]
        assert _table_markdown(rows) == "\n".join(shown), rows
    for rows in (None, "x", ["not a row", []]):
        assert _table_markdown(rows) == ""


def test_a_data_table_is_its_caption_above_its_rows():
    tables = [
        (None, ""),
        ([], ""),
        ([[{"type": "raw_text", "text": "Name"}]], "| Name |\n| --- |"),
    ]
    captions = [("A *Table*", "**A *Table***"), ("", ""), (None, ""), (1, "")]
    for (rows, table), (caption, title) in product(tables, captions):
        block = holding(type="data_table", caption=caption, rows=rows)
        assert _data_table_markdown(block) == paragraphs([title, table]), block


def test_a_container_is_its_heading_above_its_blocks():
    children = [
        (None, ""),
        ([], ""),
        (
            [{"type": "section", "text": mrkdwn("*in*")}, {"type": "divider"}],
            "**in**\n\n---",
        ),
    ]
    rich_titles = [
        (None, ""),
        (rich(), ""),
        (rich(section(run("Rich", bold=True), run("\n"))), "**Rich**"),
    ]
    for (title, plain_shown), (subtitle, under), (rich_title, shown), (
        held,
        inside,
    ) in product(TEXTS, TEXTS, rich_titles, children):
        block = holding(
            type="container",
            title=title,
            subtitle=subtitle,
            rich_text_title=rich_title,
            child_blocks=held,
        )
        assert _container_markdown(block) == paragraphs(
            [lines([shown or plain_shown, under]), inside]
        ), block


def test_a_layout_is_read_row_by_row_under_the_label_it_shows():
    items: list[tuple[object, str]] = [
        ({"block": {"type": "section", "text": mrkdwn("*in*")}}, "**in**"),
        ({"block": {"type": "divider"}, "width": "wide"}, "---"),
        ({"block": rich()}, ""),
        ({}, ""),
        ("not an item", ""),
    ]
    rows = [[], *([item] for item in items), items, items[:2][::-1]]
    fallbacks = [
        (None, ""),
        ([], ""),
        ([{"type": "section", "text": plain("in short")}], "in short"),
    ]
    labels = [("A *b*", "**A *b***"), ("", ""), (None, ""), (1, "")]
    for grid, (fallback, short), (label, title), visible in product(
        sequences(rows, 2), fallbacks, labels, (True, False, None)
    ):
        block = holding(
            type="layout",
            label=label,
            is_label_visible=visible,
            rows=[{"items": [item for item, _ in row]} for row in grid],
            fallback=fallback,
        )
        held = paragraphs(shown for row in grid for _, shown in row)
        assert _layout_markdown(block) == paragraphs(
            [title if visible else "", held or short]
        ), block
    for grid in (None, "x", ["not a row"], [{}], [{"items": "x"}]):
        assert _layout_markdown({"type": "layout", "rows": grid}) == ""


def test_only_the_objects_of_a_list_are_picked_out():
    for values in sequences([{}, {"a": 1}, "x", None, []], 3):
        picked = _dicts(list(values))
        assert picked == [value for value in values if isinstance(value, dict)]
    for value in (None, "x", {"a": 1}):
        assert _dicts(value) == []


SEGMENTS = [
    ({"label": "Kit Kat", "value": 45}, "- Kit Kat: 45"),
    ({"label": "Twix", "value": 0.5}, "- Twix: 0.5"),
]


def test_a_pie_is_a_list_of_its_segments():
    for chosen in sequences(SEGMENTS, 3):
        shown = lines(line for _, line in chosen)
        assert _segments_markdown([segment for segment, _ in chosen]) == shown
    assert _segments_markdown(None) == ""


def test_each_point_of_a_series_stands_in_the_row_of_its_category():
    values = {
        ("p50", "Mon"): 10,
        ("p50", "Tue"): -2.5,
        ("p|99", "Mon"): 0,
        ("p|99", "Tue"): 7,
    }
    escaped = {"p50": "p50", "p|99": "p\\|99"}
    orders = list(permutations(["Mon", "Tue"]))
    for names, categories, order, x_label in product(
        [["p50"], ["p|99", "p50"]], orders, orders, ("Day", None)
    ):
        series = [
            {"name": n, "data": [{"label": c, "value": values[n, c]} for c in order]}
            for n in names
        ]
        table = [
            [x_label or "", *(escaped[n] for n in names)],
            ["---"] * (len(names) + 1),
            *([c, *(str(values[n, c]) for n in names)] for c in categories),
        ]
        axis = holding(categories=list(categories), x_label=x_label)
        assert _series_markdown(series, axis) == lines(
            f"| {' | '.join(row)} |" for row in table
        )
        assert _series_markdown(series, {}) == ""
    assert _series_markdown(None, {"categories": ["Mon"]}) == ""


def test_a_chart_is_what_it_is_called_above_its_numbers():
    series = [{"name": "p50", "data": [{"label": "Mon", "value": 10}]}]
    table = "|  | p50 |\n| --- | --- |\n| Mon | 10 |"
    for kind, title, y_label in product(
        ("bar", "area", "line", "pie"), ("My *t*", None), ("ms", None)
    ):
        axis = holding(categories=["Mon"], y_label=y_label)
        pie = kind == "pie"
        held = (
            {"segments": [SEGMENTS[0][0]]}
            if pie
            else {"series": series, "axis_config": axis}
        )
        name = f"[{kind} chart: {title}]" if title else f"[{kind} chart]"
        unit = f"[y-axis: {y_label}]" if y_label and not pie else ""
        block = holding(title=title, chart={"type": kind, **held})
        assert _chart_markdown(block) == paragraphs(
            [lines([name, unit]), SEGMENTS[0][1] if pie else table]
        ), block
    for chart in (None, "x", {}, {"type": "pie", "segments": []}, {"type": "bar"}):
        assert _chart_markdown(holding(title="My", chart=chart)) == ""


def test_a_card_is_read_from_the_top_down():
    heroes = [
        (None, ""),
        ("not an image", ""),
        ({"type": "image", "image_url": URL, "alt_text": "A"}, f"![A]({URL})"),
    ]
    names = ("title", "subtitle", "body", "subtext")
    for (hero, picture), texts, buttons in product(
        heroes, product(FEW_TEXTS, repeat=len(names)), (None, [BUTTON])
    ):
        held = {name: text for name, (text, _) in zip(names, texts, strict=True)}
        block = holding(type="card", hero_image=hero, actions=buttons, **held)
        assert _card_markdown(block) == lines(
            [
                picture,
                *(shown for _, shown in texts),
                "[buttons: Publish]" if buttons else "",
            ]
        ), block


def test_a_heading_is_marked_by_as_many_signs_as_its_level():
    for title, (level, depth) in product(("Title", "# of runs"), HEADING_LEVELS):
        assert _heading(title, level) == f"{'#' * depth} {title}"


def test_a_header_is_written_at_its_level_or_at_the_top_one():
    titles = [(plain("Title"), "Title"), (plain("a *b* c"), "a *b* c"), *SILENT]
    for (text, title), (level, depth) in product(titles, HEADING_LEVELS):
        block = holding(type="header", level=level, text=text)
        expected = f"{'#' * depth} {title}" if title else ""
        assert _header_markdown(block) == expected, block


CARD = {"type": "card", "title": plain("First")}
# Blocks of every kind, with what each reads as.
BLOCKS: list[tuple[object, str]] = [
    ({"type": "header", "level": 2, "text": plain("Title")}, "## Title"),
    ({"type": "header"}, ""),
    (rich(section(run("\nsaid\n"))), "\nsaid\n"),
    (rich(), ""),
    ({"type": "divider"}, "---"),
    ({"type": "markdown", "text": "Deploy to **prod**?\n"}, "Deploy to **prod**?\n"),
    ({"type": "markdown", "text": "a\n\n*b*"}, "a\n\n*b*"),
    ({"type": "markdown"}, ""),
    ({"type": "section", "text": mrkdwn("Deploy to *prod*?")}, "Deploy to **prod**?"),
    ({"type": "context", "elements": [plain("answered")]}, "[context: answered]"),
    ({"type": "actions", "elements": [BUTTON]}, "[buttons: Publish]"),
    ({"type": "input", "label": plain("Why not")}, "[input: Why not]"),
    # The plan's own title is Slack's word, in the reader's language.
    (
        {"type": "plan", "title": "確認完了", "tasks": [{"title": "Using search"}]},
        "[task: Using search]",
    ),
    ({"type": "task_card", "title": "Using search"}, "[task: Using search]"),
    (
        {"type": "table", "rows": [[{"type": "raw_text", "text": "a"}]]},
        "| a |\n| --- |",
    ),
    (
        {"type": "data_table", "rows": [[{"type": "raw_text", "text": "a"}]]},
        "| a |\n| --- |",
    ),
    ({"type": "image", "alt_text": "the receipt"}, "[image: the receipt]"),
    ({"type": "video"}, "[video: video]"),
    ({"type": "container", "title": plain("Build")}, "Build"),
    ({"type": "layout", "label": "Grid", "is_label_visible": True}, "**Grid**"),
    (
        {
            "type": "data_visualization",
            "chart": {"type": "pie", "segments": [{"label": "a", "value": 1}]},
        },
        "[pie chart]\n\n- a: 1",
    ),
    (CARD, "First"),
    ({"type": "carousel", "elements": [CARD, CARD]}, "First\n\nFirst"),
    ({"type": "callout", "text": plain("new")}, "new"),
    ("not a block", ""),
    ({}, ""),
]


def test_a_block_is_read_as_its_kind():
    for block, shown in BLOCKS:
        assert _block_markdown(block) == shown, block


def test_blocks_are_read_in_order_with_a_blank_line_between_them():
    for chosen in sequences(BLOCKS, 3):
        blocks = [block for block, _ in chosen]
        expected = paragraphs(shown.strip("\n") for _, shown in chosen)
        assert blocks_as_markdown(blocks) == expected, blocks
    for blocks in (None, "x", {}):
        assert blocks_as_markdown(blocks) == ""
