"""Messages read back from Slack, one of each shape the package reads.

Each file under `fixtures/observed` is a message posted to a test workspace on
2026-11-28, on 2026-08-28 for `every-markdown-syntax.json`, or on 2026-12-29 for
the quoted ones, those of code holding backticks, the checklist, the date, the
charts and the layouts, and read back with its IDs and URLs replaced. A heading
written in Slack's composer arrives inside `rich_text`, where one posted as
Markdown through the API arrives as a `header` block, so both are here.

`fixtures/mrkdwn-code.json` holds texts posted on 2026-12-29, each with the
blocks Slack read it as.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from slack_as_markdown._convert_logic import (
    blocks_as_markdown,
    message_as_markdown,
    mrkdwn_as_markdown,
)

FIXTURES = Path(__file__).parent / "fixtures"


def observed(name: str) -> object:
    """A message as Slack returned it."""
    return json.loads((FIXTURES / "observed" / f"{name}.json").read_text())


def code_blocks(name: str) -> object:
    """The blocks Slack read a text holding code as."""
    texts = json.loads((FIXTURES / "mrkdwn-code.json").read_text())
    return next(each["blocks"] for each in texts if each["name"] == name)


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

EVERY_SYNTAX = """# Heading one

## Heading two

### Heading three

Plain paragraph with **bold**, *italic*, *underscore italic*, ~~strike~~, `inline code`,
a [labelled link](https://example.com), a bare https://example.com/bare URL,
a mention <@U0123456>, a channel <#C0123456>, and an emoji 🎉.

- bullet one
- bullet two
    - nested bullet
        - deeper bullet
- bullet three

1. ordered one
2. ordered two
    1. nested ordered
3. ordered three

> a quote line
> a second quote line

```python
def hello() -> str:
    return "world"
```

```
fence without a language
```

| fruit | count | note |
| --- | --- | --- |
| りんご | 3 | 日本語セル |
| banana | 5 | plain |

---

[alt text](https://example.com/image.png)

Final paragraph."""

SHARED_FROM = "https://example.slack.com/archives/C0123456/p1795869996297349"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        # Markdown posted with `markdown_text`.
        (observed("markdown-from-api"), MARKDOWN_FROM_API),
        # A bot's message, the `text` of which loses headings and the table.
        (observed("every-markdown-syntax"), EVERY_SYNTAX),
        # A link to the message above, which Slack unfurled into a copy of it.
        (
            observed("shared-message"),
            (
                f"{SHARED_FROM}\n\n[Welt](https://example.slack.com/services/B0654321)\n\n"
                f"{MARKDOWN_FROM_API}\n\n{SHARED_FROM}"
            ),
        ),
        # Emoji made of several code points: a joined family, a keycap, a flag
        # and a heart with its variation selector, by character and by name.
        (
            observed("emoji-sequences"),
            (
                "\U0001f468\u200d\U0001f469\u200d\U0001f467 #\ufe0f\u20e3 \U0001f1ef\U0001f1f5 \u2764\ufe0f "
                "\U0001f46a #\ufe0f\u20e3 \U0001f1ef\U0001f1f5 \u2764\ufe0f "
                "\U0001f468\u200d\U0001f469\u200d\U0001f467"
            ),
        ),
        # A link Slack unfurled itself.
        (
            observed("unfurl-by-slack"),
            (
                "https://www.python.org/\n\n[Welcome to Python.org](https://www.python.org/)\n\n"
                "The official home of the Python Programming Language\n\n"
                "[image: https://www.python.org/static/opengraph-icon-200x200.png]"
            ),
        ),
        # A link an app (GitHub's) unfurled.
        (
            observed("unfurl-by-app"),
            (
                "https://github.com/iwamot/sub1\n\niwamot/sub1\n\n"
                "Replace a literal text block in a file, exactly once.\n\n"
                "Language\nGo\n\nLast updated\n16 days ago"
            ),
        ),
        # Headings, lists, a quote and a rule written in the composer, with
        # underline, which Markdown has no syntax for, on the first line.
        (
            observed("headings-from-composer"),
            (
                "underline\n# Heading 1\n## Heading 2\n### Heading 3\n1. numbered list\n\n"
                "- bulleted list\n\n> quote\n\nrule\n\n---"
            ),
        ),
        # A heading given italic, underline and strike. The composer offers no
        # bold inside a heading.
        (observed("heading-styles-from-composer"), "# ~~*Heading 1*~~"),
        # A list and a code block written inside a quote.
        (observed("quoted-list"), "> - q1\n> - q2\n\nafter"),
        (observed("quoted-code"), "> ```\n> code\n> ```\n\nafter"),
        # A checklist. Slack strikes out what is done.
        (observed("checklist"), "- [ ] a\n- [x] ~~b~~"),
        # A date sent with no words of its own to stand in for it.
        (observed("date-without-fallback"), "Posted 2024-07-11 15:03:32 UTC ok"),
        # Charts. A point of the second line stands out of the order of the axis.
        (observed("pie-chart"), "[pie chart: Candy]\n\n- Kit Kat: 45\n- Twix: 27.5"),
        (
            observed("line-chart"),
            (
                "[line chart: Latency]\n[y-axis: Latency (ms)]\n\n"
                "| Day | p50 | p99 |\n| --- | --- | --- |\n| Mon | 10 | 80 |\n| Tue | 12.5 | -1 |"
            ),
        ),
        # Grids, one with its label drawn and a fallback for older clients.
        (
            observed("layout"),
            ("**Deal summary**\n\n**Stage**: Negotiation\n\nAmount: $125\n\n---"),
        ),
        (observed("layout-label-hidden"), "only"),
        # Code that holds the characters code is written between.
        (
            observed("code-block-holding-a-fence"),
            "````\n```\ninner\n```\n````\n\nafter",
        ),
        (observed("code-holding-a-backtick"), "use ``a`b`` now"),
    ],
)
def test_message_as_markdown(message: object, expected: str):
    assert message_as_markdown(message) == expected


# The blocks Slack read each text as, and the text itself below, are the same
# but where a row says otherwise.
@pytest.mark.parametrize(
    ("blocks", "expected"),
    [
        (code_blocks("first line"), "```\ndef f():\n    return 1\n```\nafter"),
        (code_blocks("own lines"), "before\n```\na\nb\n```\nafter"),
        (code_blocks("language"), "```\npython\nx = 1\n```"),
        (code_blocks("mid line"), "text \n```\na\nb\n```\n after"),
        (code_blocks("one line"), "text \n```\na\n```\n after"),
        (code_blocks("blank edges"), "```\na\n```\n\n\nafter"),
        (code_blocks("indented"), "```\n  a\n  b\n```"),
        (code_blocks("two"), "```````\na\nb``````c\nd\n```````"),
        (code_blocks("quoted"), "> ```\n> a\n> b\n> ```\nafter"),
        (code_blocks("four"), "```\n`a\nb`\n```"),
        (code_blocks("bold around"), "**x** \n```\na\nb\n```\n **y**"),
        (code_blocks("escaped"), "```\na < b\n&\n```"),
        (code_blocks("each marked"), "> ```\n> > a\n> > b\n> > \n> ```\nafter"),
        (code_blocks("words first"), "> x \n> ```\n> a\n> b\n> ```\n>  y\n\nafter"),
        (code_blocks("lines above"), "> x\n>  \n> ```\n> a\n> b\n> ```\nafter"),
        (code_blocks("three"), "> ```\n> a\n> b\n> ```\n> after"),
        (code_blocks("no space"), "> ```\n> a\n> b\n> ```"),
        (code_blocks("unicode word"), "日```a\nb```語"),
        (code_blocks("word after"), "```a\nb```after"),
        (code_blocks("word before"), "x```a\nb``` y"),
        (code_blocks("word after then closed"), "````\na\nb```c \n````"),
        (code_blocks("kanji after"), "```a\nb```語"),
        (code_blocks("kanji before"), "日```a\nb```"),
        (code_blocks("underscore after"), "```\na\nb\n```\n_"),
        (code_blocks("punctuation"), "(\n```\na\nb\n```\n)、"),
        (code_blocks("one line word after"), "```a```b"),
        (code_blocks("digit before"), "1```a\nb```"),
        (code_blocks("five close"), "```\na\nb``\n```"),
        (code_blocks("tick before"), "```\n`a\nb\n```"),
        (code_blocks("kana mark"), "」```a\nb```。"),
    ],
)
def test_blocks_as_markdown(blocks: object, expected: str):
    assert blocks_as_markdown(blocks) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "```def f():\n    return 1```\nafter",
            "```\ndef f():\n    return 1\n```\nafter",
        ),
        ("before\n```\na\nb\n```\nafter", "before\n```\na\nb\n```\nafter"),
        ("```python\nx = 1\n```", "```\npython\nx = 1\n```"),
        ("text ```a\nb``` after", "text \n```\na\nb\n```\n after"),
        # Unlike in Slack, code of one line stays in its line.
        ("text ```a``` after", "text ```a``` after"),
        # Slack gives the paragraph after the code one blank line more.
        ("```\n\na\n\n```\n\nafter", "```\na\n```\n\nafter"),
        ("```  a\n  b```", "```\n  a\n  b\n```"),
        ("```a\nb``````c\nd```", "```````\na\nb``````c\nd\n```````"),
        ("&gt; ```a\nb```\nafter", "> ```\n> a\n> b\n> ```\nafter"),
        ("````a\nb````", "```\n`a\nb`\n```"),
        # Unlike in Slack, formatting does not reach across a code block.
        ("*x ```a\nb``` y*", "*x \n```\na\nb\n```\n y*"),
        ("```a &lt; b\n&amp;```", "```\na < b\n&\n```"),
        # Unlike in Slack, the marks of a quote are taken off the code's lines.
        (
            "&gt; ```\n&gt; a\n&gt; b\n&gt; ```\nafter",
            "> ```\n> a\n> b\n> ```\nafter",
        ),
        (
            "&gt; x ```a\nb``` y\nafter",
            "> x \n> ```\n> a\n> b\n> ```\n>  y\nafter",
        ),
        # Slack puts one blank line more above the code.
        ("&gt; x\n&gt; ```a\nb```\nafter", "> x\n> ```\n> a\n> b\n> ```\nafter"),
        # In Slack a mark of three quotes all that follows it. It is kept as
        # written.
        ("&gt;&gt;&gt; ```a\nb```\nafter", ">>> ```\n>>> a\n>>> b\n>>> ```\nafter"),
        # So is a mark without a space.
        ("&gt;```a\nb```", ">```\n>a\n>b\n>```"),
        ("日```a\nb```語", "日```a\nb```語"),
        ("```a\nb```after", "```a\nb```after"),
        ("x```a\nb``` y", "x```a\nb``` y"),
        ("```a\nb```c ```", "````\na\nb```c \n````"),
        ("```a\nb```語", "```a\nb```語"),
        ("日```a\nb```", "日```a\nb```"),
        ("```a\nb```_", "```\na\nb\n```\n_"),
        ("(```a\nb```)、", "(\n```\na\nb\n```\n)、"),
        ("```a```b", "```a```b"),
        ("1```a\nb```", "1```a\nb```"),
        ("```a\nb`````", "```\na\nb``\n```"),
        ("````a\nb```", "```\n`a\nb\n```"),
        # Slack takes a full-width mark next to the backticks for a letter.
        ("」```a\nb```。", "」\n```\na\nb\n```\n。"),
    ],
)
def test_mrkdwn_as_markdown(text: str, expected: str):
    assert mrkdwn_as_markdown(text) == expected
