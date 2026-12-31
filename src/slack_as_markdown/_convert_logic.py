"""Pure logic for reading what a Slack message shows, as Markdown.

A message says what it says in three shapes, and all three are read here:
its **blocks**, the **attachments** an app that predates them hangs off it,
and the **mrkdwn** strings inside both. What is left out is the `text`
field, which for anything drawn rather than typed is a summary Slack
writes — headings flattened into the paragraph below them, tables gone
entirely, nested numbering restarted, a locale-dependent notice appended
where the message holds a widget.

Every block that carries words is read: `rich_text`, `header` and `table`
from Slack's Markdown renderer, `markdown`, `section` and `context` from
what apps post — the last as the aside Slack draws it as — `image` and
`video` for what they show, `divider` for the
rule it draws, and `plan` (or the `task_card` Slack drew before it) for
the tools a reply used and how each of them ended. `data_visualization` is
read for the numbers its chart draws. `container`, `layout`, `card` and
`carousel` hold other things to read, and are read for those. The widgets
are read as well — the buttons a message offers and the field it asks to be
typed in — since a widget still drawn is one still waiting to be used; a widget
that has been used is gone from the message by then. They are named as
what they are and not as words anyone said. A `file` reference carries
nothing at all.

Inside `rich_text`, an element of a kind not read here is read through the
`fallback` Slack hangs on it for clients that do not know the kind, and
through its own inline elements where it carries none. A block of a kind
not read here is read for the text objects it holds. Either way, a kind
Slack adds later still reads as the words it holds.
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime, timedelta
from itertools import groupby
from operator import itemgetter

# The Markdown wrappers for a text run's styles, innermost first.
_STYLE_MARKERS = (("italic", "*"), ("bold", "**"), ("strike", "~~"))

# The inline elements that may come with nothing but IDs: what each is called,
# and the fields that say which one it is.
_NAMED_BY_ID = {
    "canvas": ("canvas", ("file_id",)),
    "canvas_message_unfurl": ("message", ("root_message_channel", "root_message_ts")),
    "file": ("file", ("file_id",)),
    "list_record": ("list record", ("file_id", "record_id")),
    "message_mention": ("message", ("channel_id", "message_ts")),
    "salesforce_data_field": (
        "Salesforce field",
        (
            "salesforce_field_label",
            "salesforce_field_api_name",
            "salesforce_record_id",
        ),
    ),
    "team": ("team", ("team_id",)),
}

# The words of one paragraph, without the spaces around them. Two newlines with
# nothing but spaces between them are a blank line, which ends the paragraph.
_PARAGRAPH = re.compile(r"\S+(?:(?!\s*\n\s*\n)\s+\S+)*")

# What a list indents by per level. Four spaces put a nested item past the
# marker of the item above it whether that marker is a bullet or a number of up
# to two digits, which is what Markdown reads as nesting rather than as a list
# of its own.
_LIST_INDENT = 4

# The deepest a list can say it is nested. No list is anywhere near as deep, and
# the spaces before an item would be all there is of one that said so.
_MAX_LIST_INDENT = 100

# How many dicts and lists of a block can sit in each other. A real message has
# about a dozen, and reading this many is far from what Python can follow.
_MAX_NESTING = 100

# The largest number that starts an item of a list in Markdown, which reads no
# more than nine digits as one.
_MAX_LIST_NUMBER = 999_999_999

# The deepest heading Markdown gives a level to.
_MAX_HEADING_LEVEL = 6

# Code, between three backticks or one. Three open code only where no letter or
# digit stands before them, and close it only where none stands after; where
# more than three stand together, the last three close (observed 2026-12-29).
_MRKDWN_CODE = r"(?<![^\W_])```(?s:.+?)```(?![^\W_]|`)|`[^`\n]+?`"

# Code wins over links inside it; a link wins over code markers in its label.
# Only schemes Slack linkifies are links. A date is a moment, how to show it,
# perhaps where it links to, and the sender's own words for it. Anything else
# Slack writes in angle brackets — a mention, a channel, a user group — is a
# reference, kept as written: the name after its `|` is a name, not text to
# format.
_MRKDWN_SPAN = re.compile(
    rf"(?P<code>{_MRKDWN_CODE})"
    r"|<(?P<url>(?:https?|mailto):[^|>\s]+)(?:\|(?P<label>[^>]*))?>"
    r"|<!date\^(?P<timestamp>-?[0-9]+)\^(?P<format>[^|>^]*)"
    r"(?:\^(?P<date_url>[^|>]+))?(?:\|(?P<fallback>[^>]*))?>"
    r"|(?P<reference><[^<>\n]*>)"
)

# What Slack draws bold, italic and struck out, and how Markdown writes each.
_MRKDWN_STYLES = (
    (
        re.compile(r"(?<![^\W_]|\*|`)\*(?!\s)([^\*\n]+?)(?<!\s)\*(?![^\W_]|\*|`)"),
        r"**\1**",
    ),
    (re.compile(r"(?<![^\W_]|_|`)_(?!\s)([^_\n]+?)(?<!\s)_(?![^\W_]|_)"), r"*\1*"),
    (
        re.compile(r"(?<![^\W_]|~|`)~(?!\s)([^~\n]+?)(?<!\s)~(?![^\W_]|~|`)"),
        r"~~\1~~",
    ),
)


def blocks_as_markdown(blocks: object) -> str:
    """
    Read a message's blocks as the Markdown they were rendered from.

    Args:
        blocks (object): A message's `blocks`, as Slack returns them.

    Returns:
        str: The message as Markdown, blocks separated by a blank line;
            empty when nothing in it carries text.
    """
    rendered = (_block_markdown(block) for block in _dicts(blocks))
    return "\n\n".join(text for text in (part.strip("\n") for part in rendered) if text)


def _block_markdown(block: object) -> str:
    """
    Read one block as Markdown.

    Args:
        block (object): One block of a message.

    Returns:
        str: The block's Markdown, empty for a block carrying no text, and
            for one nested too deep to be a block of Slack's.
    """
    if not isinstance(block, dict) or _is_nested_too_deep(block):
        return ""
    return _kind_of_block_markdown(block)


def _is_nested_too_deep(value: object) -> bool:
    """
    Say whether a value holds more dicts and lists in each other than is read.

    Args:
        value (object): A block, or an element of one.

    Returns:
        bool: Whether they are more than `_MAX_NESTING`.
    """
    layer = [value]
    for _ in range(_MAX_NESTING + 1):
        held = [each for each in layer if isinstance(each, dict | list)]
        if not held:
            return False
        layer = [
            each
            for one in held
            for each in (one.values() if isinstance(one, dict) else one)
        ]
    return True


def _kind_of_block_markdown(block: dict) -> str:
    """
    Read one block as its kind is read.

    Args:
        block (dict): One block of a message.

    Returns:
        str: The block's Markdown, empty for a block carrying no text.
    """
    match block.get("type"):
        case "header":
            return _header_markdown(block)
        case "rich_text":
            return _rich_text_markdown(block.get("elements"))
        case "table":
            return _table_markdown(block.get("rows"))
        case "data_table":
            return _data_table_markdown(block)
        case "data_visualization":
            return _chart_markdown(block)
        case "divider":
            return "---"
        case "markdown":
            text = block.get("text")
            return text if isinstance(text, str) else ""
        case "section":
            return _section_markdown(block)
        case "image":
            return _image_markdown(block)
        case "video":
            return _video_markdown(block)
        case "context":
            return _context_markdown(block.get("elements"))
        case "plan":
            return _tasks_markdown(block.get("tasks"))
        case "actions":
            return _actions_markdown(block.get("elements"))
        case "input":
            return _input_markdown(block)
        case "task_card":
            return _task_markdown(block)
        case "container":
            return _container_markdown(block)
        case "layout":
            return _layout_markdown(block)
        case "card":
            return _card_markdown(block)
        case "carousel":
            return blocks_as_markdown(block.get("elements"))
        case _:
            return _unknown_block_markdown(block)


def _unknown_block_markdown(block: dict) -> str:
    """
    Read a block of a kind not read here, as the words it holds.

    A block that carries words carries them in a text object, as its `text`
    or among its `elements`, the way `section` and `context` do.

    Args:
        block (dict): A block.

    Returns:
        str: The block's text objects, empty when it holds none.
    """
    texts = [
        _text_object_markdown(text)
        for text in (block.get("text"), *_dicts(block.get("elements")))
    ]
    return "\n".join(text for text in texts if text)


def _header_markdown(block: dict) -> str:
    """
    Read a header block as an ATX heading.

    Slack keeps the level a `#`, `##` or `###` was written at, so the
    heading comes back at the depth it went out.

    Args:
        block (dict): A header block.

    Returns:
        str: The heading, empty when it carries no text.
    """
    text = block.get("text")
    title = text.get("text") if isinstance(text, dict) else None
    if not isinstance(title, str) or not title:
        return ""
    return _heading(title, block.get("level"))


def _heading(title: str, level: object) -> str:
    """
    Write a title as an ATX heading.

    Args:
        title (str): The heading's text.
        level (object): What Slack gives as the heading's level.

    Returns:
        str: The heading, at the top level where Markdown has no such level.
    """
    if not isinstance(level, int) or not 1 <= level <= _MAX_HEADING_LEVEL:
        level = 1
    return f"{'#' * level} {title}"


def _context_markdown(elements: object) -> str:
    """
    Read a context block as the aside it is drawn as.

    Slack draws a context line small and grey, under what the message
    says rather than as part of it — a receipt naming who answered, a
    notice about what went wrong. Marking it keeps it from reading as
    something the sender said.

    Args:
        elements (object): The context block's elements.

    Returns:
        str: The elements' text as one bracketed line, empty when none of
            them carries any.
    """
    texts = [_text_object_markdown(element) for element in _dicts(elements)]
    shown = " ".join(text for text in texts if text)
    return f"[context: {shown}]" if shown else ""


def _text_object_markdown(text_object: object) -> str:
    """
    Read a text object as Markdown.

    A `mrkdwn` object holds what was posted, in Slack's own flavour, so its
    emphasis and its links are written back as Markdown — the same two
    things `rich_text` carries structurally. A `plain_text` one is read as
    it stands.

    Args:
        text_object (object): A block's text object.

    Returns:
        str: The object's text, empty when it carries none.
    """
    if not isinstance(text_object, dict):
        return ""
    text = text_object.get("text")
    if not isinstance(text, str) or not text:
        return ""
    if text_object.get("type") == "mrkdwn":
        return mrkdwn_as_markdown(text)
    return text


def mrkdwn_as_markdown(text: object) -> str:
    """
    Read a mrkdwn string as Markdown.

    Args:
        text (object): A string in Slack's own flavour.

    Returns:
        str: The same string as Markdown, empty for a value that is no string.
    """
    if not isinstance(text, str):
        return ""
    # Links must be opaque to emphasis, including emphasis around a link, and
    # so must the code blocks, which are written out whole here.
    # Choosing a prefix absent from the input keeps literal text from being
    # mistaken for a protected link when those links are put back.
    prefix = "\0"
    while prefix in text:
        prefix += "\0"
    links: dict[str, str] = {}

    def protect(match: re.Match[str]) -> str:
        # Code on one line has no emphasis read in it, so it can stay.
        if match["code"] is not None and "\n" not in match["code"]:
            return match[0]
        opening, shown, closing = _mrkdwn_span(
            match.groupdict(default=""), text[: match.start()], text[match.end() :]
        )
        token = f"{prefix}{len(links)}{prefix}"
        links[token] = shown
        return f"{opening}{token}{closing}"

    protected = _MRKDWN_SPAN.sub(protect, text)
    converted = _mrkdwn_styles(_unescape(protected))
    return re.sub(
        rf"{re.escape(prefix)}[0-9]+{re.escape(prefix)}",
        lambda match: links[match[0]],
        converted,
    )


def _mrkdwn_span(span: dict[str, str], before: str, after: str) -> tuple[str, str, str]:
    """
    Read what emphasis must not reach into: code, a link, a date or a reference.

    Args:
        span (dict[str, str]): The groups of `_MRKDWN_SPAN`, empty where the
            text has none.
        before (str): The text before it.
        after (str): The text after it.

    Returns:
        tuple[str, str, str]: What goes before it, its Markdown and what goes
            after it.
    """
    if span["code"]:
        return _mrkdwn_code_block(span["code"], before, after)
    if span["reference"]:
        return "", _unescape(span["reference"]), ""
    if span["timestamp"]:
        date = _mrkdwn_date(
            span["timestamp"], span["format"], span["date_url"], span["fallback"]
        )
        return "", date, ""
    return "", _mrkdwn_link(span["url"], span["label"]), ""


def _mrkdwn_link(url: str, label: str) -> str:
    """
    Read a link in a mrkdwn string as Markdown.

    Args:
        url (str): Where it points, as it is written in the string.
        label (str): What it is shown as, empty where it has no label.

    Returns:
        str: The link, or the URL alone where it has no label.
    """
    target = _unescape(url)
    return f"[{_mrkdwn_styles(_unescape(label))}]({target})" if label else target


def _mrkdwn_date(timestamp: str, form: str, url: str, fallback: str) -> str:
    """
    Read a date in a mrkdwn string as a date element is read.

    Args:
        timestamp (str): The date's moment, in digits.
        form (str): How the date is to be shown, as it is written.
        url (str): Where the date links to, empty where it does not.
        fallback (str): The sender's own words for it, empty without any.

    Returns:
        str: The date's words, linked where the sender linked them.
    """
    words = _date_text(
        {
            "timestamp": _whole_number(timestamp),
            "format": _unescape(form),
            "fallback": _unescape(fallback),
        }
    )
    return _link_markdown({"text": words, "url": _unescape(url)}, as_markdown=True)


def _whole_number(digits: str, base: int = 10) -> int | None:
    """
    Read a whole number.

    Args:
        digits (str): The number as it is written.
        base (int): The base it is written in, 10 or 16.

    Returns:
        int | None: The number, or None where the text is none, or one of
            more digits than Python reads.
    """
    try:
        return int(digits, base)
    except ValueError:
        return None


def _mrkdwn_code_block(code: str, before: str, after: str) -> tuple[str, str, str]:
    """
    Read code of several lines in a mrkdwn string as a code block.

    Slack draws such code apart from the text around it, and takes whatever
    follows the opening backticks for the code's first line, a language's
    name included (observed 2026-12-29). Markdown takes a line that opens a
    fence for its language and ends the fence only on a line of its own, so
    the backticks are given lines of their own. In a quote, those lines
    carry the quote's mark.

    Args:
        code (str): The code, with the three backticks on either side of it.
        before (str): The string's text up to the code.
        after (str): The string's text from the code on.

    Returns:
        tuple[str, str, str]: What starts the block's line, the block, and
            what starts the line of the text after it.
    """
    line = before.rpartition("\n")[2]
    quote = re.match(r"(?:&gt;|>)+ ?", line)
    written = quote[0] if quote else ""
    inner = _without_quote_marks(code[3:-3]) if written else code[3:-3]
    mark = _unescape(written)
    block = _fenced(_unescape(inner)).replace("\n", f"\n{mark}")
    return (
        "" if line == written else f"\n{written}",
        block,
        "" if not after or after.startswith("\n") else f"\n{written}",
    )


def _without_quote_marks(code: str) -> str:
    """
    Take the marks of a quote off the lines of the code in it.

    Someone who marks every line of a quote marks the code's as well.

    Args:
        code (str): The code. Its first line follows the opening backticks.

    Returns:
        str: The code without the marks, or as it stands where one of the
            lines below the first has none.
    """
    first, *rest = code.split("\n")
    if not all(re.match(r"&gt;|>", line) for line in rest):
        return code
    return "\n".join([first, *(re.sub(r"^(?:&gt;|>) ?", "", line) for line in rest)])


def _actions_markdown(elements: object) -> str:
    """
    Read an actions block as the widgets it draws.

    Buttons are named together, in the order they are offered, since what
    they are is one choice; anything else that names itself — a menu, a
    date picker — is named on a line of its own.

    Args:
        elements (object): The actions block's elements.

    Returns:
        str: The widgets as bracketed notes, empty when none names itself.
    """
    buttons: list[str] = []
    others: list[str] = []
    for element in _dicts(elements):
        if element.get("type") == "button":
            label = _widget_label(element)
            if label:
                buttons.append(label)
            continue
        shown = _widget_markdown(element)
        if shown:
            others.append(shown)
    lines = [f"[buttons: {' | '.join(buttons)}]"] if buttons else []
    return "\n".join(lines + others)


def _widget_markdown(element: object) -> str:
    """
    Read one widget on its own, as what it lets a reader do.

    Args:
        element (object): A widget — an actions element, or the accessory
            a section hangs on its right.

    Returns:
        str: The widget as a bracketed note, empty when it names nothing.
    """
    if not isinstance(element, dict):
        return ""
    if element.get("type") == "image":
        return _image_markdown(element)
    label = _widget_label(element)
    if not label:
        return ""
    return (
        f"[buttons: {label}]" if element.get("type") == "button" else f"[menu: {label}]"
    )


def _input_markdown(block: dict) -> str:
    """
    Read an input block as the field it asks to be filled in.

    Args:
        block (dict): An input block.

    Returns:
        str: The field under its label, or under what its element prompts
            for; empty when it says neither.
    """
    label = _text_object_markdown(block.get("label"))
    element = block.get("element")
    if not label and isinstance(element, dict):
        label = _widget_label(element)
    return f"[input: {label}]" if label else ""


def _widget_label(element: dict) -> str:
    """
    Read what a widget calls itself.

    A block element names itself in a text object; an attachment's own
    button — the shape apps used before Block Kit — names itself in a
    plain string. A widget with nothing to show for a label falls back to
    what it prompts for.

    Args:
        element (dict): One widget.

    Returns:
        str: The widget's label, empty when it has none.
    """
    text = element.get("text")
    if isinstance(text, str) and text:
        return mrkdwn_as_markdown(text)
    return _text_object_markdown(text) or _text_object_markdown(
        element.get("placeholder")
    )


def _tasks_markdown(tasks: object) -> str:
    """
    Read a plan block's tasks as the tools the reply used.

    A task's title is written as it stands, as whatever the app that
    streamed the `task_update` chunk wrote: stripping a phrase such as
    `Using ` off it would be a rule that fits one writer's phrasing and
    mangles every other. The plan's own title is not read: it heads the
    tasks rather than saying what the reply did.

    What a tool was given and what it returned are not here — the thread
    never showed them — so neither reaches the model.

    Args:
        tasks (object): The plan block's `tasks`.

    Returns:
        str: One task per line, an unfinished or failed one saying so.
    """
    lines = (_task_markdown(task) for task in _dicts(tasks))
    return "\n".join(line for line in lines if line)


def _task_markdown(task: object) -> str:
    """
    Read one task as the tool it names.

    A `plan` holds its tasks in a list; a `task_card` — how Slack drew the
    same `task_update` chunks before — is one task, flat in the block.
    Both reach here.

    Args:
        task (object): One task, or a task card.

    Returns:
        str: The tool as a bracketed note, empty when the task names none.
    """
    if not isinstance(task, dict):
        return ""
    title = task.get("title")
    if not isinstance(title, str) or not title:
        return ""
    status = task.get("status")
    if isinstance(status, str) and status and status != "complete":
        return f"[task: {title} — {status.replace('_', ' ')}]"
    return f"[task: {title}]"


def _section_markdown(block: dict) -> str:
    """
    Read a section block as its text and its fields.

    Args:
        block (dict): A section block.

    Returns:
        str: The block's text, its fields on lines of their own, and the
            widget it hangs on the right; empty when it carries none.
    """
    texts = [
        _text_object_markdown(block.get("text")),
        *(_text_object_markdown(field) for field in _dicts(block.get("fields"))),
        _widget_markdown(block.get("accessory")),
    ]
    return "\n".join(text for text in texts if text)


def _container_markdown(block: dict) -> str:
    """
    Read a container block as its heading above the blocks it holds.

    A `rich_text_title` wins over a plain `title` when both are given, as
    it does where Slack draws them.

    Args:
        block (dict): A container block.

    Returns:
        str: The heading and the blocks, empty when neither carries text.
    """
    title = _block_markdown(block.get("rich_text_title")).strip("\n")
    heading = [
        title or _text_object_markdown(block.get("title")),
        _text_object_markdown(block.get("subtitle")),
    ]
    parts = [
        "\n".join(line for line in heading if line),
        blocks_as_markdown(block.get("child_blocks")),
    ]
    return "\n\n".join(part for part in parts if part)


def _layout_markdown(block: dict) -> str:
    """
    Read a layout block as the blocks in its grid, row by row.

    The label is drawn only where the sender asked for it. The `fallback`
    says the same again for clients that cannot draw the grid, so it is
    read only where the grid says nothing.

    Args:
        block (dict): A layout block.

    Returns:
        str: The label and the blocks, empty when neither carries text.
    """
    items = [
        item for row in _dicts(block.get("rows")) for item in _dicts(row.get("items"))
    ]
    held = blocks_as_markdown([item.get("block") for item in items])
    label = block.get("label")
    shown = block.get("is_label_visible") is True and isinstance(label, str) and label
    parts = [
        f"**{label}**" if shown else "",
        held or blocks_as_markdown(block.get("fallback")),
    ]
    return "\n\n".join(part for part in parts if part)


def _dicts(value: object) -> list[dict]:
    """
    Pick the objects out of a list.

    Args:
        value (object): What should be a list of objects.

    Returns:
        list[dict]: The objects in it, none when it is not a list.
    """
    return (
        [each for each in value if isinstance(each, dict)]
        if isinstance(value, list)
        else []
    )


def _card_markdown(block: dict) -> str:
    """
    Read a card block from the top of the card down.

    Args:
        block (dict): A card block.

    Returns:
        str: The card's picture, texts and buttons, empty when it has none.
    """
    hero_image = block.get("hero_image")
    parts = [
        _image_markdown(hero_image) if isinstance(hero_image, dict) else "",
        _text_object_markdown(block.get("title")),
        _text_object_markdown(block.get("subtitle")),
        _text_object_markdown(block.get("body")),
        _text_object_markdown(block.get("subtext")),
        _actions_markdown(block.get("actions")),
    ]
    return "\n".join(part for part in parts if part)


def _image_markdown(block: dict) -> str:
    """
    Read an image block as the picture it shows.

    An image hosted somewhere reachable is written as Markdown so the URL
    travels with it; one held in Slack is named instead, since its URL
    needs the workspace's credentials to open.

    Args:
        block (dict): An image block.

    Returns:
        str: The image's title and the image itself.
    """
    lines = []
    title = _text_object_markdown(block.get("title"))
    if title:
        lines.append(title)
    alt = block.get("alt_text")
    alt = alt if isinstance(alt, str) else ""
    url = block.get("image_url")
    if isinstance(url, str) and url:
        lines.append(f"![{alt}]({url})")
    elif alt:
        lines.append(f"[image: {alt}]")
    return "\n".join(lines)


def _video_markdown(block: dict) -> str:
    """
    Read a video block as the video it embeds.

    Args:
        block (dict): A video block.

    Returns:
        str: The video, named and linked where it says where it is, with
            its description under it.
    """
    title = _text_object_markdown(block.get("title")) or "video"
    url = block.get("title_url") or block.get("video_url")
    named = f"[video: {title}]"
    lines = [f"{named}({url})" if isinstance(url, str) and url else named]
    description = _text_object_markdown(block.get("description"))
    if description:
        lines.append(description)
    return "\n".join(lines)


def _rich_text_markdown(elements: object) -> str:
    """
    Read a rich text block as Markdown.

    Its elements are a flat sequence, and the paragraph sections carry the
    newlines between them, so the parts are written out one after another
    rather than joined. Not always, though: a paragraph running straight
    into a fence ends without one (observed in a real thread), so anything
    that has to start its own line is given one. A list is a run of sibling
    elements of its own — one per indent level, deeper items sitting
    between the shallower ones they belong under — which is why numbering
    is counted across them here and not inside a single element.

    Args:
        elements (object): The rich text block's elements.

    Returns:
        str: The elements' Markdown.
    """
    written = ""
    above = ""
    numbering: dict[int, tuple[str, int]] = {}
    for element in _dicts(elements):
        kind = element.get("type")
        if kind == "rich_text_list":
            begins = _list_break(element, numbering) if written else ""
            shown, numbering = _list_markdown(element, numbering)
            written += _line_break(written) + begins + _bordered(element, shown)
            above = kind
            continue
        # Anything else ends the run, so the next list starts counting again.
        numbering = {}
        if kind == "rich_text_section":
            shown = _inline_markdown(element.get("elements"))
            written += _paragraph_break(above, shown) + shown
            above = kind if shown else above
            continue
        written += _line_break(written)
        match kind:
            case "rich_text_quote":
                written += _quote_markdown(element.get("elements"))
            case "rich_text_preformatted":
                written += _bordered(element, _preformatted_markdown(element))
            case "rich_text_header":
                written += _rich_header_markdown(element)
            case "rich_text_divider":
                # A rule right under a paragraph line would read as that
                # line's heading underline, so it gets a blank line above.
                if written and not written.endswith("\n\n"):
                    written += "\n"
                written += "---\n"
            case _:
                shown = _unknown_element_markdown(element)
                written += _paragraph_break(above, shown) + shown
        above = kind if isinstance(kind, str) else ""
    return written


def _rich_header_markdown(element: dict) -> str:
    """
    Read a heading written in a message as an ATX heading.

    Slack draws a heading bold, and its composer offers no bold inside one,
    so the heading's own styles never include it; the `fallback` it carries
    for older clients is the bold that stands in for the heading (observed
    2026-11-28). The styles the heading does carry are written as they are.

    Args:
        element (dict): A `rich_text_header` element.

    Returns:
        str: The heading, ending in a newline; empty when it carries no text.
    """
    title = _inline_markdown(element.get("elements")).strip()
    if not title:
        return ""
    return f"{_heading(title, element.get('level'))}\n"


def _unknown_element_markdown(element: dict) -> str:
    """
    Read a rich text element of a kind not read here.

    Args:
        element (dict): A rich text element.

    Returns:
        str: The element's `fallback`, read as a rich text element, or its
            own inline elements where it offers no fallback. Empty where
            it is nested too deep to be an element of Slack's.
    """
    if _is_nested_too_deep(element):
        return ""
    fallback = element.get("fallback")
    shown = (
        _rich_text_markdown([fallback])
        if isinstance(fallback, dict)
        else _inline_markdown(element.get("elements"))
    )
    text = shown.strip("\n")
    return f"{text}\n" if text else ""


def _line_break(written: str) -> str:
    """
    Say what puts the next element on a line of its own.

    Args:
        written (str): The block's Markdown so far.

    Returns:
        str: A newline, or nothing where a line starts already.
    """
    return "\n" if written and not written.endswith("\n") else ""


def _paragraph_break(above: str, shown: str) -> str:
    """
    Say what keeps a paragraph out of the list or quote above it.

    Markdown reads a line of text right under a list item or a quote as more
    of it.

    Args:
        above (str): The type of the element above.
        shown (str): The paragraph's Markdown.

    Returns:
        str: A newline, or nothing where the paragraph needs none.
    """
    follows = above in ("rich_text_list", "rich_text_quote")
    return "\n" if follows and shown and not shown.startswith("\n") else ""


def _list_break(element: dict, numbering: dict[int, tuple[str, int]]) -> str:
    """
    Say what makes a list begin under a line of text.

    Markdown reads a number other than one right under a line of text as more
    of the text, unless it goes on with a numbered list.

    Args:
        element (dict): A `rich_text_list` element.
        numbering (dict[int, tuple[str, int]]): The style and last number
            reached at each indent level by the lists above this one.

    Returns:
        str: A newline, or nothing where the list needs none.
    """
    if element.get("style") != "ordered" or _list_start(element) in (None, 1):
        return ""
    style, _ = numbering.get(_list_indent(element), ("", 0))
    return "" if style == "ordered" else "\n"


def _list_markdown(
    element: dict, numbering: dict[int, tuple[str, int]]
) -> tuple[str, dict[int, tuple[str, int]]]:
    """
    Read one list element as its items' lines.

    A list that does not begin at one says where it begins, and is
    numbered from there; one that says nothing continues the run above it,
    which is how Slack writes the part of a list that follows a nested one.

    Args:
        element (dict): A `rich_text_list` element.
        numbering (dict[int, tuple[str, int]]): The style and last number
            reached at each indent level by the lists above this one.

    Returns:
        tuple[str, dict[int, tuple[str, int]]]: One line per item, each
            ending in a newline, and the numbering for the list below.
            Levels deeper than this element's are left out of it, so a
            nested list that comes back later starts from one again.
    """
    indent = _list_indent(element)
    style = "ordered" if element.get("style") == "ordered" else "bullet"
    number = _number_before(_list_start(element), style, numbering.get(indent))
    before = " " * _list_margin(indent, numbering)
    lines: list[str] = []
    for item in _dicts(element.get("elements")):
        number += 1
        prefix = f"{before}{_list_marker(style, number)}"
        body = _inline_markdown(item.get("elements")).strip("\n")
        lines.append(_with_prefix(prefix, f"{_checkbox(item)}{body}"))
    shallower = {at: level for at, level in numbering.items() if at < indent}
    return (
        "".join(f"{line}\n" for line in lines),
        {**shallower, indent: (style, number)},
    )


def _list_marker(style: str, number: int) -> str:
    """
    Write what an item of a list opens with.

    Args:
        style (str): `ordered`, or `bullet`.
        number (int): The item's number, which a bullet does not show.

    Returns:
        str: The marker and the space after it.
    """
    return f"{number}. " if style == "ordered" else "- "


def _list_margin(indent: int, numbering: dict[int, tuple[str, int]]) -> int:
    """
    Say how many spaces the items of a list have before their markers.

    Args:
        indent (int): How many lists the list is nested in.
        numbering (dict[int, tuple[str, int]]): The style and last number
            reached at each indent level by the lists above this one.

    Returns:
        int: Enough to be past the marker of the item above at every level,
            which takes more under a number of three digits or more.
    """
    return sum(
        max(_LIST_INDENT, len(_list_marker(*numbering.get(level, ("bullet", 0)))))
        for level in range(indent)
    )


def _list_indent(element: dict) -> int:
    """
    Say how many lists a list is nested in.

    Args:
        element (dict): A `rich_text_list` element.

    Returns:
        int: The list's `indent`, 0 where that is no depth of a list.
    """
    indent = element.get("indent")
    if not isinstance(indent, int) or not 0 <= indent <= _MAX_LIST_INDENT:
        return 0
    return indent


def _number_before(
    start: int | None, style: str, reached: tuple[str, int] | None
) -> int:
    """
    Say which number a list's first item comes after.

    Args:
        start (int | None): The number the list asks to be counted from.
        style (str): The list's style.
        reached (tuple[str, int] | None): The style and last number of the
            list before it at its level.

    Returns:
        int: The number, 0 for a list that counts from one.
    """
    if start is not None:
        return start - 1
    return reached[1] if reached is not None and reached[0] == style else 0


def _checkbox(item: dict) -> str:
    """
    Read whether an item of a checklist is done.

    Args:
        item (dict): A list's item, which says so in `checked` where the
            list is a checklist (observed 2026-12-29).

    Returns:
        str: The box Markdown's task lists start an item with, or nothing for
            an item of any other list.
    """
    checked = item.get("checked")
    if not isinstance(checked, bool):
        return ""
    return "[x] " if checked else "[ ] "


def _list_start(element: dict) -> int | None:
    """
    Say what number a list asks to be counted from.

    Slack writes `start` on a list that does not begin at one, alongside
    an `offset` one less than it; a list beginning at one says neither
    (measured 2026-08-29, on lists written `1.`, `10.` and `0.`, nested
    and not). Reading `start` is reading both.

    Args:
        element (dict): A `rich_text_list` element.

    Returns:
        int | None: The first number, or None where the list does not say one
            that Markdown can start a list with.
    """
    start = element.get("start")
    if not isinstance(start, int) or isinstance(start, bool):
        return None
    return start if 0 <= start <= _MAX_LIST_NUMBER else None


def _with_prefix(prefix: str, body: str) -> str:
    """
    Put a list marker on a body, aligning any lines under the first.

    Args:
        prefix (str): The indent and marker the first line takes.
        body (str): The item's text.

    Returns:
        str: The item as it is written in Markdown.
    """
    first, *rest = body.split("\n")
    padding = " " * len(prefix)
    return "\n".join([f"{prefix}{first}", *(f"{padding}{line}" for line in rest)])


def _quote_markdown(elements: object) -> str:
    """
    Read a quote element as quoted lines.

    Args:
        elements (object): The quote's inline elements.

    Returns:
        str: The quote, each of its lines marked, ending in a newline.
    """
    return _quoted(_inline_markdown(elements).strip("\n"))


def _bordered(element: dict, shown: str) -> str:
    """
    Mark a list or a code block as quoted where Slack draws it as one.

    A quote element holds paragraphs alone. A list or a code block inside a
    quote stays an element of its own, whose `border` is the bar Slack draws
    beside a quote (observed 2026-12-29).

    Args:
        element (dict): A `rich_text_list` or `rich_text_preformatted` element.
        shown (str): What the element reads as, ending in a newline.

    Returns:
        str: The same, with each line marked as quoted where it has the bar.
    """
    return _quoted(shown.removesuffix("\n")) if element.get("border") else shown


def _quoted(body: str) -> str:
    """
    Mark every line of a text as quoted.

    Args:
        body (str): The text, without a newline at its end.

    Returns:
        str: The quote, ending in a newline, or nothing for no text.
    """
    if not body:
        return ""
    quoted = "\n".join(f"> {line}" for line in body.split("\n"))
    return f"{quoted}\n"


def _preformatted_markdown(element: dict) -> str:
    """
    Read a preformatted element as a fenced code block.

    Slack keeps the language a fence was opened with, and leaves it off a
    fence opened without one. Styling is not read inside a fence: what is
    in it is code, and its characters stand for themselves.

    Args:
        element (dict): A `rich_text_preformatted` element.

    Returns:
        str: The fenced block, ending in a newline.
    """
    language = element.get("language")
    named = language if isinstance(language, str) else ""
    body = _inline_markdown(element.get("elements"), as_markdown=False)
    return f"{_fenced(body, named)}\n"


def _fenced(code: str, language: str = "") -> str:
    """
    Write a text as a fenced code block.

    Args:
        code (str): The code. The newlines around it are left out.
        language (str): The language the fence names, if any.

    Returns:
        str: The code between fences longer than any backticks in it, without
            a newline at the end.
    """
    body = code.strip("\n")
    fence = "`" * max(3, _longest_backticks(body) + 1)
    return f"{fence}{language}\n{body}\n{fence}"


def _longest_backticks(text: str) -> int:
    """
    Measure the longest run of backticks in a text.

    Code is closed by as many backticks as opened it, so the markers around
    code that holds some have to be longer than any run in it.

    Args:
        text (str): The text.

    Returns:
        int: The length of the run, 0 where there is no backtick.
    """
    return max(map(len, re.findall(r"`+", text)), default=0)


def _code_span(text: str) -> str:
    """
    Write a text as inline code.

    Args:
        text (str): The code, without spaces around it.

    Returns:
        str: The code between markers longer than any backticks in it, and a
            space apart from them where it starts or ends with one.
    """
    marker = "`" * (_longest_backticks(text) + 1)
    gap = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{marker}{gap}{text}{gap}{marker}"


def _table_markdown(rows: object) -> str:
    """
    Read a table block as a Markdown table.

    Slack marks no row as the header, so the first one is taken for it —
    which is where a Markdown table's header row was when Slack rendered it.

    Args:
        rows (object): The table's rows, each a list of cells.

    Returns:
        str: The table, empty when no row holds a cell.
    """
    if not isinstance(rows, list):
        return ""
    lines: list[str] = []
    for row in rows:
        if not isinstance(row, list) or not row:
            continue
        cells = [_cell_markdown(cell) for cell in row]
        lines.append(f"| {' | '.join(cells)} |")
        if len(lines) == 1:
            lines.append(f"| {' | '.join('---' for _ in cells)} |")
    return "\n".join(lines)


def _data_table_markdown(block: dict) -> str:
    """
    Read a data table block as its caption over a Markdown table.

    Slack shows the caption as a title above the table, and takes the
    first row for the header, as a Markdown table does.

    Args:
        block (dict): A data table block.

    Returns:
        str: The caption in bold and the table, each left out when empty.
    """
    caption = block.get("caption")
    title = f"**{caption}**" if isinstance(caption, str) and caption else ""
    table = _table_markdown(block.get("rows"))
    return "\n\n".join(part for part in (title, table) if part)


def _chart_markdown(block: dict) -> str:
    """
    Read a data visualization block as the numbers its chart draws.

    Args:
        block (dict): A data visualization block.

    Returns:
        str: What the chart is, above a list of a pie's segments or a table
            of the series of any other chart; empty when it has no numbers.
    """
    chart = block.get("chart")
    if not isinstance(chart, dict):
        return ""
    axis = chart.get("axis_config")
    axis = axis if isinstance(axis, dict) else {}
    numbers = _segments_markdown(chart.get("segments")) or _series_markdown(
        chart.get("series"), axis
    )
    if not numbers:
        return ""
    heading = _chart_heading(
        _drawn(chart.get("type")),
        _drawn(block.get("title")),
        _drawn(axis.get("y_label")),
    )
    return f"{heading}\n\n{numbers}"


def _chart_heading(kind: str, title: str, y_label: str) -> str:
    """
    Write what a chart is.

    Args:
        kind (str): The chart's type.
        title (str): The chart's title.
        y_label (str): What its numbers measure.

    Returns:
        str: The chart by its type and title, above what its numbers measure
            where it says so.
    """
    named = f"{kind} chart".strip()
    return "\n".join(
        [
            f"[{named}: {title}]" if title else f"[{named}]",
            *([f"[y-axis: {y_label}]"] if y_label else []),
        ]
    )


def _drawn(value: object) -> str:
    """
    Read a label or a number of a chart as the text it is drawn as.

    Args:
        value (object): What a chart gives as a label or a number.

    Returns:
        str: The text, empty for what is neither, and for a number of more
            digits than Python writes.
    """
    if not isinstance(value, str | int | float):
        return ""
    try:
        return str(value)
    except ValueError:
        return ""


def _segments_markdown(segments: object) -> str:
    """
    Read the segments of a pie chart as a list.

    Args:
        segments (object): A pie chart's `segments`.

    Returns:
        str: Each segment's label and value, empty when there is none.
    """
    return "\n".join(
        f"- {_drawn(s.get('label'))}: {_drawn(s.get('value'))}"
        for s in _dicts(segments)
    )


def _series_markdown(series: object, axis: dict) -> str:
    """
    Read the series of a chart as a table, one row for each category.

    A point belongs to the category it names, wherever it stands in its
    series.

    Args:
        series (object): A bar, area or line chart's `series`.
        axis (dict): The chart's `axis_config`.

    Returns:
        str: The table, empty when there is no series.
    """
    named = _series_points(series)
    categories = axis.get("categories")
    if not named or not isinstance(categories, list):
        return ""
    rows = [
        [_drawn(axis.get("x_label")), *(name for name, _ in named)],
        *(
            [each, *(points.get(each, "") for _, points in named)]
            for each in map(_drawn, categories)
        ),
    ]
    return _table_markdown(
        [[{"type": "raw_text", "text": cell} for cell in row] for row in rows]
    )


def _series_points(series: object) -> list[tuple[str, dict[str, str]]]:
    """
    Read the points of each series of a chart.

    Args:
        series (object): A bar, area or line chart's `series`.

    Returns:
        list[tuple[str, dict[str, str]]]: Each series' name, and its points'
            values by the category each point names.
    """
    return [
        (
            _drawn(each.get("name")),
            {
                _drawn(point.get("label")): _drawn(point.get("value"))
                for point in _dicts(each.get("data"))
            },
        )
        for each in _dicts(series)
    ]


def _cell_markdown(cell: object) -> str:
    """
    Read one table cell as the text of a single row.

    A Markdown table's cell cannot hold a line break or an unescaped pipe,
    so a cell holding either is written as one that can be read back.

    Args:
        cell (object): One cell: a rich text block, a `raw_text` or
            `raw_number` object holding its text as it stands, or an
            `action_cell` holding a button.

    Returns:
        str: The cell's text.
    """
    if not isinstance(cell, dict):
        return ""
    raw = cell.get("text")
    if isinstance(raw, str):
        text = raw
    elif cell.get("type") == "action_cell":
        text = _widget_markdown(cell.get("element"))
    else:
        text = _rich_text_markdown(cell.get("elements"))
    return " ".join(text.split("\n")).replace("|", "\\|").strip()


def _inline_markdown(elements: object, *, as_markdown: bool = True) -> str:
    """
    Read a run of inline elements as Markdown.

    Neighbours of one style share its markers. Slack splits a bold sentence
    around a mention in it, and markers closing right against others that
    open would not read as either.

    Args:
        elements (object): The inline elements of a section, quote, list
            item, or preformatted span.
        as_markdown (bool): Whether to write the run's styling and links
            back as Markdown, or leave the characters as they stand.

    Returns:
        str: The run's text.
    """
    runs = [
        (
            _marked_styles(element) if as_markdown else {},
            _inline_element(element, as_markdown=as_markdown),
        )
        for element in _dicts(elements)
    ]
    return "".join(
        _styled("".join(text for _, text in run), style)
        for style, run in groupby(runs, key=itemgetter(0))
    )


def _marked_styles(element: dict) -> dict[str, bool]:
    """
    Say which styles go around an inline element.

    Args:
        element (dict): One inline element.

    Returns:
        dict[str, bool]: The styles Markdown has a marker for that are on,
            none for an element with a URL, whose label carries its own.
    """
    style = element.get("style")
    if not isinstance(style, dict) or element.get("url"):
        return {}
    names = ("code", *(name for name, _ in _STYLE_MARKERS))
    return {name: True for name in names if style.get(name)}


def _inline_element(element: dict, *, as_markdown: bool) -> str:
    """
    Read one inline element as Markdown, without the styles around it.

    A link Slack marks `truncated` carries a shortened form for display in
    its text, so the URL is written instead — which is what a bare URL in
    the Markdown was to begin with. A mention, a channel and an emoji are
    written back in the source form the renderer took them from, since
    that is the form the next reply will arrive in too.

    Args:
        element (dict): One inline element.
        as_markdown (bool): Whether to write links back as Markdown.

    Returns:
        str: The element's text, empty for an element carrying none.
    """
    kind = element.get("type")
    match kind:
        case "user" | "canvas_user_mention":
            return _reference("@", element.get("user_id"))
        case "channel":
            return _reference("#", element.get("channel_id"))
        case "usergroup":
            return _reference("!subteam^", element.get("usergroup_id"))
        case "broadcast":
            return _reference("!", element.get("range"))
        case "emoji":
            return _emoji_markdown(element)
        case "date":
            words = _date_text(element)
        case "color":
            value = element.get("value")
            return value if isinstance(value, str) else ""
        case _:
            # A kind not read here keeps whatever words it carries.
            values = (element.get(key) for key in ("text", "label", "fallback"))
            words = next((v for v in values if isinstance(v, str) and v), "")
    shown = _link_markdown({**element, "text": words}, as_markdown=as_markdown)
    return shown or _named_by_id(element)


def _named_by_id(element: dict) -> str:
    """
    Name an inline element that comes with nothing but IDs.

    Args:
        element (dict): One inline element.

    Returns:
        str: What the element is and its IDs as a bracketed note, empty for
            a kind that is not named so, and where it gives no ID.
    """
    kind = element.get("type")
    if not isinstance(kind, str) or kind not in _NAMED_BY_ID:
        return ""
    noun, keys = _NAMED_BY_ID[kind]
    named = [value for key in keys if isinstance(value := element.get(key), str)]
    return f"[{noun}: {' '.join(named)}]" if named else ""


def _date_text(element: dict) -> str:
    """
    Read a date element as the text that stands in for it.

    Slack draws a date in the time zone of whoever reads it. Its `fallback`
    is the sender's own wording of it. Slack takes a date without one too
    (observed 2026-12-29), and that is written in UTC in place of the
    `{...}` tokens of its format, whose other words stay.

    Args:
        element (dict): A date element.

    Returns:
        str: The date, empty where there is none to read.
    """
    fallback = element.get("fallback")
    if isinstance(fallback, str) and fallback:
        return fallback
    shown = _utc_text(element.get("timestamp"))
    form = element.get("format")
    if not shown or not isinstance(form, str) or not form:
        return shown
    # One date and time stands for all the tokens: `{date} at {time}` is one
    # moment written in two parts.
    return re.sub(r"(?s)\{\w+\}(?:.*\{\w+\})?", lambda _: shown, form)


def _utc_text(timestamp: object) -> str:
    """
    Write a moment as its date and time in UTC.

    Args:
        timestamp (object): The seconds since 1970 Slack gives for it.

    Returns:
        str: The date and time, empty for what is no whole number, and for a
            moment outside the years 1 to 9999.
    """
    if not isinstance(timestamp, int):
        return ""
    try:
        at = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(seconds=timestamp)
    except OverflowError:
        return ""
    return f"{at.replace(tzinfo=None)} UTC"


def _emoji_markdown(element: dict) -> str:
    """
    Write an emoji as the character it stands for.

    Slack gives a standard emoji's code points in `unicode`, joined by `-`
    — a skin tone is one of them (`1f44d-1f3fb`) — and gives none for an
    emoji a workspace added, which is written back by its name. So is one
    whose code points name no character.

    Args:
        element (dict): An emoji element.

    Returns:
        str: The emoji, empty when the element names nothing.
    """
    code = element.get("unicode")
    characters = _characters(code) if isinstance(code, str) else ""
    name = element.get("name")
    named = f":{name}:" if isinstance(name, str) and name else ""
    return characters or named


def _characters(code: str) -> str:
    """
    Read code points as the characters they name.

    Args:
        code (str): Code points in base 16, joined by `-`.

    Returns:
        str: The characters, empty where one of the code points names none,
            as half of a UTF-16 surrogate pair does.
    """
    points = [_whole_number(point, 16) for point in code.split("-")]
    named = [
        chr(point)
        for point in points
        if point is not None
        and 0 <= point <= sys.maxunicode
        and not 0xD800 <= point <= 0xDFFF
    ]
    return "".join(named) if len(named) == len(points) else ""


def _reference(sigil: str, identifier: object) -> str:
    """
    Write a mention back in the form Slack reads it in.

    Args:
        sigil (str): What marks the kind of reference (`@`, `#`, `!`).
        identifier (object): The referenced ID or range.

    Returns:
        str: The reference, empty when the element names nothing.
    """
    if not isinstance(identifier, str) or not identifier:
        return ""
    return f"<{sigil}{identifier}>"


def _link_markdown(element: dict, *, as_markdown: bool) -> str:
    """
    Read an element that may point somewhere as Markdown.

    A label that runs over a blank line is linked paragraph by paragraph,
    since a Markdown link ends where its paragraph does.

    Args:
        element (dict): A link element, or another with a `text` to show and
            perhaps a `url`.
        as_markdown (bool): Whether to write the link back as Markdown, or
            as the bare URL it stands for.

    Returns:
        str: The link, as a labelled one only where it has a label of its
            own to carry, or the label where there is no URL.
    """
    url = element.get("url")
    label = element.get("text")
    if not isinstance(url, str) or not url:
        return label if isinstance(label, str) else ""
    if (
        not as_markdown
        or not isinstance(label, str)
        or not label.strip()
        or label == url
        or element.get("truncated") is True
    ):
        return url
    style = element.get("style")
    style = style if isinstance(style, dict) else {}
    return _PARAGRAPH.sub(lambda words: f"[{_styled(words[0], style)}]({url})", label)


def _styled(text: str, style: dict) -> str:
    """
    Write a text run's styles back as Markdown.

    The markers go inside the run's own surrounding spaces, since Markdown
    reads emphasis by what sits against the marker. Each paragraph of the run
    has markers of its own, since Markdown ends emphasis and inline code where
    the paragraph ends.

    Args:
        text (str): The run's text.
        style (dict): The run's styles, as Slack marks them.

    Returns:
        str: The run, wrapped in the markers for the styles it carries.
    """

    def wrap(words: re.Match[str]) -> str:
        shown = _code_span(words[0]) if style.get("code") else words[0]
        for name, marker in _STYLE_MARKERS:
            if style.get(name):
                shown = f"{marker}{shown}{marker}"
        return shown

    return _PARAGRAPH.sub(wrap, text)


def attachments_as_markdown(attachments: object) -> str:
    """
    Read a message's attachments as the Markdown they show.

    Attachments are what an app hung off a message before Block Kit, and
    plenty of apps still post them — a GitHub workflow notification is one
    message carrying nothing but an attachment. Their strings are mrkdwn,
    including the fields Slack does not list in `mrkdwn_in`: an app writes
    a title as `<url|label>` whether or not it says the field is mrkdwn.

    Args:
        attachments (object): A message's `attachments`, as Slack returns
            them.

    Returns:
        str: The attachments as Markdown, each separated by a blank line.
    """
    rendered = (_attachment_markdown(each) for each in _dicts(attachments))
    return "\n\n".join(text for text in rendered if text)


def _attachment_markdown(attachment: dict) -> str:
    """
    Read one attachment, in the order it is shown.

    Its buttons are read last, where they are drawn. `fallback` stands in
    only where nothing else carries anything, which is what it is for.

    An attachment that carries blocks is read from them instead of from its
    `text` and `fields`, for the reason a message is: a message shared into
    another holds the original's blocks here, and its `text` is the same
    summary that loses headings, lists and code fences (observed
    2026-11-28). Slack marks that kind of attachment `is_msg_unfurl`, and
    writes its footer itself, in the reader's language; that footer is left
    out, and the link to the original is read in its place.

    Args:
        attachment (dict): One attachment.

    Returns:
        str: The attachment as Markdown.
    """
    shared = attachment.get("is_msg_unfurl") is True
    body = blocks_as_markdown(_attachment_blocks(attachment))
    parts = [
        _attachment_string(attachment, "pretext"),
        _linked(attachment, "author_name", "author_link"),
        _linked(attachment, "title", "title_link"),
        body or _attachment_string(attachment, "text"),
        "" if body else _attachment_fields_markdown(attachment.get("fields")),
        _attachment_image_markdown(attachment),
        "" if shared else _attachment_string(attachment, "footer"),
        _shared_from(attachment) if shared else "",
        _actions_markdown(attachment.get("actions")),
    ]
    shown = "\n\n".join(part for part in parts if part)
    return shown or _attachment_string(attachment, "fallback")


def _attachment_blocks(attachment: dict) -> list:
    """
    Find the blocks an attachment carries.

    A shared message read back from a channel's history holds the original's
    blocks as the attachment's own `blocks`; a message event has been seen to
    hold them in `message_blocks` instead, each entry wrapping one message.

    Args:
        attachment (dict): One attachment.

    Returns:
        list: The blocks, empty when the attachment carries none.
    """
    blocks = attachment.get("blocks")
    if isinstance(blocks, list) and blocks:
        return blocks
    found: list = []
    for entry in _dicts(attachment.get("message_blocks")):
        message = entry.get("message")
        inner = message.get("blocks") if isinstance(message, dict) else None
        found.extend(inner if isinstance(inner, list) else [])
    return found


def _shared_from(attachment: dict) -> str:
    """
    Say where a shared message was shared from.

    Args:
        attachment (dict): The attachment a shared message is held in.

    Returns:
        str: The original message's URL, empty when the attachment gives none.
    """
    url = attachment.get("from_url")
    return url if isinstance(url, str) else ""


def _attachment_image_markdown(attachment: dict) -> str:
    """
    Read the picture an attachment shows.

    An attachment names no alt text for its image, so the URL is all
    there is to say about it.

    Args:
        attachment (dict): One attachment.

    Returns:
        str: The image as a bracketed note, empty when it shows none.
    """
    url = attachment.get("image_url") or attachment.get("thumb_url")
    return f"[image: {url}]" if isinstance(url, str) and url else ""


def _attachment_fields_markdown(fields: object) -> str:
    """
    Read an attachment's fields as their titles and values.

    Args:
        fields (object): The attachment's `fields`.

    Returns:
        str: One field per paragraph, its title above its value.
    """
    rendered = []
    for field in _dicts(fields):
        lines = [
            _attachment_string(field, "title"),
            _attachment_string(field, "value"),
        ]
        shown = "\n".join(line for line in lines if line)
        if shown:
            rendered.append(shown)
    return "\n\n".join(rendered)


def _attachment_string(attachment: dict, key: str) -> str:
    """
    Read one of an attachment's strings as Markdown.

    Args:
        attachment (dict): An attachment, or one of its fields.
        key (str): The string to read.

    Returns:
        str: The string as Markdown, empty when it holds none.
    """
    value = attachment.get(key)
    return mrkdwn_as_markdown(value) if isinstance(value, str) and value else ""


def _linked(attachment: dict, text_key: str, url_key: str) -> str:
    """
    Link a line where the attachment says where it points.

    Whether the line holds a link already is read from its mrkdwn, since
    its Markdown cannot tell a link from text that opens on a bracket,
    like a `[WIP]` title. Markdown does not nest links, so a line holding
    one keeps its own.

    Args:
        attachment (dict): One attachment.
        text_key (str): The line's mrkdwn string.
        url_key (str): The URL the attachment gives for it.

    Returns:
        str: The line as Markdown, linked only where both halves are there
            and the line holds no link of its own.
    """
    text = _attachment_string(attachment, text_key)
    url = attachment.get(url_key)
    if not text or not isinstance(url, str) or not url:
        return text
    return text if _holds_link(attachment.get(text_key)) else f"[{text}]({url})"


def _holds_link(text: object) -> bool:
    """
    Say whether a mrkdwn string holds a link.

    Args:
        text (object): What should be a mrkdwn string.

    Returns:
        bool: Whether a link or a date that links somewhere is in it, outside
            of code.
    """
    return isinstance(text, str) and any(
        span["url"] or span["date_url"] for span in _MRKDWN_SPAN.finditer(text)
    )


def _unescape(content: str) -> str:
    """
    Unescape Slack formatting characters.

    Unescape &, < and >, since Slack replaces these with their HTML equivalents.
    See also: https://api.slack.com/reference/surfaces/formatting#escaping

    Args:
        content (str): The input string containing Slack formatting.

    Returns:
        str: The unescaped string.
    """
    return content.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def _mrkdwn_styles(content: str) -> str:
    """
    Convert Slack mrkdwn to Markdown format.

    Only spans that Slack itself renders as formatting are converted: a marker
    adjacent to a letter or digit in any script, or to another marker of the
    same kind, is literal text in Slack's renderer, so `snake_case_names`,
    `2*3*4` and `日本語_強調_です` pass through unchanged. So is a marker
    opening right after a backtick, as in ``x `*b*`` (measured 2026-11-23
    on `*`, `_` and `~`), and a `*` or `~` closing right before one, as in
    ``*b*` x`` — though ``_i_` x`` is italic (measured 2026-11-24).
    See also: https://api.slack.com/reference/surfaces/formatting#basics

    Args:
        content (str): The input string in Slack mrkdwn format.

    Returns:
        str: The converted string in Markdown format.
    """
    # The split captures the code, so code sits at the odd indexes; a part at
    # an even index is text even when it opens on a backtick nothing closes.
    parts = re.split(rf"({_MRKDWN_CODE})", content)
    return "".join(
        _text_styles(part) if index % 2 == 0 else part
        for index, part in enumerate(parts)
    )


def _text_styles(text: str) -> str:
    """
    Convert the mrkdwn formatting of a text that holds no code.

    Args:
        text (str): The text in Slack mrkdwn format.

    Returns:
        str: The text in Markdown format.
    """
    for slack, markdown in _MRKDWN_STYLES:
        text = slack.sub(markdown, text)
    return text


def message_as_markdown(message: object) -> str:
    """
    Read a Slack message as Markdown.

    The blocks are read first, and the `text` stands in, read as mrkdwn,
    where they carry nothing: a message posted as plain text has no blocks
    at all. What the message's attachments show comes after, since Slack
    draws them under it. The files a message carries are not read: their
    names and contents are for the caller to fetch and place.

    Args:
        message (object): A message, as `conversations.history` or
            `conversations.replies` returns it.

    Returns:
        str: The message as Markdown, empty when it shows nothing.
    """
    if not isinstance(message, dict):
        return ""
    spoken = blocks_as_markdown(message.get("blocks")).strip()
    if not spoken:
        text = message.get("text")
        spoken = mrkdwn_as_markdown(text).strip() if isinstance(text, str) else ""
    attached = attachments_as_markdown(message.get("attachments"))
    return "\n\n".join(part for part in (spoken, attached) if part)
