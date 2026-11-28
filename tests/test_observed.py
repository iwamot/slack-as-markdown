"""Messages read back from Slack, one of each shape the package reads.

Each fixture is a message posted to a test workspace on 2026-11-28 and read
back with `conversations.history`, with the workspace's IDs and URLs
replaced. A heading written in Slack's composer arrives inside `rich_text`,
where one posted as Markdown through the API arrives as a `header` block,
so both are here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from slack_as_markdown import message_as_markdown

OBSERVED = Path(__file__).parent / "fixtures" / "observed"

MARKDOWN_FROM_API = (
    "# Heading 1\n\n## Heading 2\n\n### Heading 3\n\n"
    "**bold** and *italic* and ~~strike~~ and `code` and [link](https://example.com)\n\n"
    "- bullet 1\n    1. ordered under bullet\n    2. second under bullet\n- bullet 2\n\n"
    "1. number 1\n    - nested bullet\n2. number 2\n\n"
    "> a quoted line\n\n"
    '```python\ndef hello():\n    return "world"\n```\n\n'
    "---\n\n"
    "\U0001f389 \U0001f44d\U0001f3fb <@U0123456> <#C0123456> <!here>"
)

SHARED_FROM = "https://example.slack.com/archives/C0123456/p1795869996297349"

EXPECTED = {
    # Markdown posted with `markdown_text`.
    "markdown-from-api.json": MARKDOWN_FROM_API,
    # A link to the message above, which Slack unfurled into a copy of it.
    "shared-message.json": (
        f"{SHARED_FROM}\n\n[Welt](https://example.slack.com/services/B0654321)\n\n"
        f"{MARKDOWN_FROM_API}\n\n{SHARED_FROM}"
    ),
    # Emoji made of several code points: a joined family, a keycap, a flag
    # and a heart with its variation selector, by character and by name.
    "emoji-sequences.json": (
        "\U0001f468\u200d\U0001f469\u200d\U0001f467 #\ufe0f\u20e3 \U0001f1ef\U0001f1f5 \u2764\ufe0f "
        "\U0001f46a #\ufe0f\u20e3 \U0001f1ef\U0001f1f5 \u2764\ufe0f "
        "\U0001f468\u200d\U0001f469\u200d\U0001f467"
    ),
    # A link Slack unfurled itself.
    "unfurl-by-slack.json": (
        "https://www.python.org/\n\n[Welcome to Python.org](https://www.python.org/)\n\n"
        "The official home of the Python Programming Language\n\n"
        "[image: https://www.python.org/static/opengraph-icon-200x200.png]"
    ),
    # A link an app (GitHub's) unfurled.
    "unfurl-by-app.json": (
        "https://github.com/iwamot/sub1\n\niwamot/sub1\n\n"
        "Replace a literal text block in a file, exactly once.\n\n"
        "Language\nGo\n\nLast updated\n16 days ago"
    ),
    # Headings, lists, a quote and a rule written in the composer, with
    # underline, which Markdown has no syntax for, on the first line.
    "headings-from-composer.json": (
        "underline\n# Heading 1\n## Heading 2\n### Heading 3\n1. numbered list\n\n"
        "- bulleted list\n\n> quote\n\nrule\n\n---"
    ),
    # A heading given italic, underline and strike. The composer offers no
    # bold inside a heading.
    "heading-styles-from-composer.json": "# ~~*Heading 1*~~",
}


def test_every_fixture_has_an_expectation():
    assert sorted(path.name for path in OBSERVED.glob("*.json")) == sorted(EXPECTED)


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_an_observed_message_reads_as_what_it_showed(name):
    message = json.loads((OBSERVED / name).read_text())
    assert message_as_markdown(message) == EXPECTED[name]
