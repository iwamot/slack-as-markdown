from __future__ import annotations

import json
import re
from itertools import product
from pathlib import Path

from slack_as_markdown._convert import (
    _MRKDWN_SPAN,
    _mrkdwn_code_block,
    _mrkdwn_date,
    _mrkdwn_styles,
    _unescape,
    blocks_as_markdown,
    mrkdwn_as_markdown,
)


def test_mrkdwn_links_preserve_targets_and_labels_through_surrounding_formatting():
    paths = ("a_b", "_a_", "*a*", "~a~", "日本語", "x?first=_a_&next=*b*")
    labels = (
        (None, None),
        ("report", "report"),
        ("*bold*", "**bold**"),
        ("`code`", "`code`"),
        ("a_b", "a_b"),
    )
    wrappers = (("", ""), ("*", "**"), ("_", "*"), ("~", "~~"))
    for path, (label, shown_label), (marker, markdown), prefix in product(
        paths, labels, wrappers, ("", "\0literal\0 ")
    ):
        url = f"https://example.com/{path}/"
        wire_url = url.replace("&", "&amp;")
        link = f"<{wire_url}|{label}>" if label is not None else f"<{wire_url}>"
        shown = f"[{shown_label}]({url})" if shown_label is not None else url
        text = f"{prefix}{marker}see {link} and {link}{marker}"
        expected = f"{prefix}{markdown}see {shown} and {shown}{markdown}"
        assert mrkdwn_as_markdown(text) == expected, text


def slack_escaped(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# How a date may be shown, and what that says in UTC of the moment Slack's
# documentation takes for its examples.
DATE_FORMATS = (
    ("{date}", "2014-02-18 14:39:42 UTC"),
    ("{date} at {time}", "2014-02-18 14:39:42 UTC"),
    ("Posted {date_num} {time_secs}", "Posted 2014-02-18 14:39:42 UTC"),
    ("Q&A < {ago}", "Q&A < 2014-02-18 14:39:42 UTC"),
)
DATE_FALLBACKS = ("February 18th, 2014 at 6:39 AM PST", "*Feb* 18_th_ > Q&A", "", None)
DATE_LINKS = (None, "https://example.com/", "https://example.com/a^b?x=_1_&y=2")


def test_a_date_is_the_senders_words_or_its_moment_in_utc_linked_where_it_links():
    wrappers = (("", ""), ("*", "**"), ("_", "*"), ("~", "~~"))
    for (form, in_utc), fallback, url, (marker, markdown) in product(
        DATE_FORMATS, DATE_FALLBACKS, DATE_LINKS, wrappers
    ):
        date = f"<!date^1392734382^{slack_escaped(form)}"
        if url is not None:
            date += f"^{slack_escaped(url)}"
        if fallback is not None:
            date += f"|{slack_escaped(fallback)}"
        date += ">"
        # The words are shown as given: nothing in them is formatting.
        words = fallback or in_utc
        shown = f"[{words}]({url})" if url is not None else words
        match = _MRKDWN_SPAN.fullmatch(date)
        assert match is not None, date
        assert _mrkdwn_date(match) == shown, date
        text = f"{marker}due {date} or {date}{marker}"
        expected = f"{markdown}due {shown} or {shown}{markdown}"
        assert mrkdwn_as_markdown(text) == expected, text
        assert mrkdwn_as_markdown(f"`{date}`") == f"`{_unescape(date)}`", date


# Code that reads otherwise than it stands wherever it is taken for text.
CODE = (
    "<https://example.com/_a_/>",
    "<https://example.com/*a*/|*label*>",
    "*bold* _italic_ ~strike~",
    "a < b && b > c",
    "literal &lt; and &amp;",
)
# Code of several lines. The first line is code whatever it says.
CODE_LINES = (
    "<https://example.com/a>\n*literal*",
    "python\n*text*, _text_ and ~text~",
    "if 4*q + r - t < n*t:\n    q, r = 10*q, 10*(r-n*t)",
    "a\n\n  b",
    "`a`\nb`",
)


def test_mrkdwn_code_preserves_literal_links_and_formatting():
    for body, marker, (before, shown_before), (after, shown_after) in product(
        CODE,
        ("`", "```"),
        (("", ""), ("*before* ", "**before** "), ("日本語 ", "日本語 ")),
        (("", ""), (" _after_", " *after*")),
    ):
        expected = f"{shown_before}{marker}{body}{marker}{shown_after}"
        wires = [slack_escaped(body)] + ([body] if "&" not in body else [])
        for wire in wires:
            text = f"{before}{marker}{wire}{marker}{after}"
            assert mrkdwn_as_markdown(text) == expected, text


def test_mrkdwn_code_of_several_lines_is_a_block_apart_from_the_text():
    for code, start, end, (before, above), (after, below) in product(
        CODE_LINES,
        ("", "\n"),
        ("", "\n"),
        (
            ("", ""),
            ("*b*\n", "**b**\n"),
            ("*b* ", "**b** \n"),
            ("*b*\n\n", "**b**\n\n"),
        ),
        (("", ""), ("\n_a_", "\n*a*"), (" _a_", "\n *a*"), ("\n\n_a_", "\n\n*a*")),
    ):
        text = f"{before}```{start}{slack_escaped(code)}{end}```{after}"
        shown = mrkdwn_as_markdown(text)
        assert shown == f"{above}```\n{code}\n```{below}", text


def test_mrkdwn_code_in_a_quote_stays_in_it():
    for code, mark, start, end, marked in product(
        CODE_LINES,
        ("&gt;", "&gt; ", "&gt;&gt;&gt; "),
        ("", "\n"),
        ("", "\n"),
        (False, True),
    ):
        # The code's own lines may carry the mark of a quote as well.
        inner = f"{start}{slack_escaped(code)}{end}"
        wire = inner.replace("\n", "\n&gt; ") if marked else inner
        quote = mark.replace("&gt;", ">")
        block = f"```\n{code}\n```".replace("\n", f"\n{quote}")
        for (before, above), (after, below) in product(
            (("", ""), ("x ", f"x \n{quote}")),
            (("", ""), ("\ny", "\ny"), (" y", f"\n{quote} y")),
        ):
            text = f"{mark}{before}```{wire}```{after}"
            assert mrkdwn_as_markdown(text) == f"{quote}{above}{block}{below}", text


# Where Slack's reading of a text is not followed, and what is read instead.
UNLIKE_SLACK = {
    # Code of one line stays in its line.
    "one line": "text ```a``` after",
    # The marks of a quote are taken off the code's own lines.
    "each marked": "> ```\n> a\n> b\n> ```\nafter",
    # A mark of three quotes all that follows it, and is kept as written.
    "three": ">>> ```\n>>> a\n>>> b\n>>> ```\nafter",
    # Formatting does not reach across a code block.
    "bold around": "*x \n```\na\nb\n```\n y*",
    # Slack takes a full-width mark next to the backticks for a letter.
    "kana mark": "」\n```\na\nb\n```\n。",
}


def test_code_in_a_text_is_what_slack_took_for_code():
    # Texts posted on 2026-12-29, with the blocks Slack read each of them as.
    fixture = Path(__file__).parent / "fixtures" / "mrkdwn-code.json"
    observed = json.loads(fixture.read_text())
    assert UNLIKE_SLACK.keys() <= {message["name"] for message in observed}
    for message in observed:
        name = message["name"]
        shown = mrkdwn_as_markdown(message["text"])
        read = blocks_as_markdown(message["blocks"])
        if name in UNLIKE_SLACK:
            assert shown == UNLIKE_SLACK[name], name
            assert shown != read, name
            continue
        # How many blank lines part two paragraphs says nothing, and neither
        # does a missing space after the mark of a quote.
        lines = [
            [
                re.sub(r"^>(?=[^ ])", "> ", line)
                for line in markdown.split("\n")
                if line.strip("> ")
            ]
            for markdown in (shown, read)
        ]
        assert lines[0] == lines[1], name


def test_a_letter_next_to_the_backticks_keeps_code_from_opening_or_closing():
    letters, others = ("a", "1", "é", "語"), ("", " ", "(", ".", "_", "\n")
    for code, before, after in product(
        ("x", "x\ny", "*b*"), (*letters, *others), (*letters, *others)
    ):
        text = f"{before}```{code}```{after}"
        found = [match["code"] for match in _MRKDWN_SPAN.finditer(text)]
        if before in others and after in others:
            assert found == [f"```{code}```"], text
        else:
            # What single backticks hold is still code.
            assert not any((span or "").startswith("```") for span in found), text


def test_a_code_block_is_its_opening_its_lines_and_what_follows():
    for code, before, after in product(
        CODE_LINES, ("", "x ", "x\n"), ("", " y", "\ny")
    ):
        match = _MRKDWN_SPAN.search(f"{before}```{slack_escaped(code)}```{after}")
        assert match is not None
        opening, block, closing = _mrkdwn_code_block(match)
        assert block == f"```\n{code}\n```"
        # Whatever is around it, the block has its lines to itself.
        assert f"\n{before}{opening}".endswith("\n")
        assert f"{closing}{after}\n".startswith("\n")
        assert closing in ("", "\n")


def test_text_reads_the_same_after_code_or_a_backtick_nothing_closes():
    # Code and a stray backtick end before the text does, and the space
    # after them is what the text would otherwise start against: neither
    # changes how the text after them reads.
    tokens = ("*", "_", "~", "a", " ", "日", "\n")
    leads = ("` ", "``` ", "`code` ", "```code``` ", "`a ` ")
    for length in range(6):
        for body in map("".join, product(tokens, repeat=length)):
            converted = _mrkdwn_styles(body)
            for lead in leads:
                assert _mrkdwn_styles(lead + body) == lead + converted, (lead, body)


def test_unescaping_reverses_slacks_escaping():
    # Slack escapes &, <, and > in message text, & first. Text that already
    # reads like an escape, as &lt; typed by a person does, comes back as
    # typed rather than unescaped twice.
    pieces = (
        "&",
        "<",
        ">",
        "&lt;",
        "&gt;",
        "&amp;",
        "a;",
        "日本語",
        "#include <stdio.h>\n",
    )
    for size in range(4):
        for selected in product(pieces, repeat=size):
            text = "".join(selected)
            escaped = (
                text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            )
            assert _unescape(escaped) == text, text


def test_mrkdwn_converts_formatting_and_nothing_else():
    # Each token maps to what it becomes: links turn into Markdown links,
    # references, code, markers inside a word and markers across a line
    # break stay as written, and formatting at word boundaries turns into
    # Markdown.
    tokens = {
        "<https://example.com/foo_bar_baz>": "https://example.com/foo_bar_baz",
        "<https://example.com/_a_|a _label_>": "[a *label*](https://example.com/_a_)",
        "<@U123>": "<@U123>",
        "<#C1|gen_eral>": "<#C1|gen_eral>",
        "<#C1|_x_>": "<#C1|_x_>",
        "<!subteam^S1|@_team_>": "<!subteam^S1|@_team_>",
        "<!here>": "<!here>",
        "<!channel>": "<!channel>",
        "<!everyone>": "<!everyone>",
        "<!date^1392734382^{date} at {time}|Feb 18th, 6:39 AM PST>": (
            "Feb 18th, 6:39 AM PST"
        ),
        "<!date^1392734382^{date}^https://example.com/_a_|_Feb_ 18>": (
            "[_Feb_ 18](https://example.com/_a_)"
        ),
        "*a\nb*": "*a\nb*",
        "snake_case_name": "snake_case_name",
        "__init__": "__init__",
        "foo*bar*baz": "foo*bar*baz",
        "approx~1~2": "approx~1~2",
        "_lead_ing": "_lead_ing",
        "**dbl**": "**dbl**",
        "__dbl__": "__dbl__",
        "~~dbl~~": "~~dbl~~",
        "*dbl**": "*dbl**",
        "__dbl_": "__dbl_",
        "2*3*4": "2*3*4",
        "a~b~c": "a~b~c",
        "日本語_強調_です": "日本語_強調_です",
        "`*code*`": "`*code*`",
        "```_block_```": "```_block_```",
        "*b*": "**b**",
        "_i_": "*i*",
        "~s~": "~~s~~",
        "_*b i*_": "***b i***",
        "*_b i_*": "***b i***",
        "(*b*)": "(**b**)",
        "*b*.": "**b**.",
        "_i_,": "*i*,",
        "*b*と": "*b*と",
        "これは*b*": "これは*b*",
        # Markers with a space on their inner side.
        "* b*": "* b*",
        "*b *": "*b *",
        "* b *": "* b *",
        "_ i_": "_ i_",
        "_i _": "_i _",
        "_ i _": "_ i _",
        "~ s~": "~ s~",
        "~s ~": "~s ~",
        "~ s ~": "~ s ~",
        "**": "**",
        "__": "__",
        "~~": "~~",
        "* *": "* *",
        "_   _": "_   _",
        "\n* item\n* item": "\n* item\n* item",
        "```a `*b*` c```": "```a `*b*` c```",
        "<https://example.com>": "https://example.com",
        "<http://example.com|the docs>": "[the docs](http://example.com)",
        "<mailto:a@example.com|mail us>": "[mail us](mailto:a@example.com)",
        "2 &lt; 3": "2 < 3",
    }
    for size in range(1, 4):
        for selected in product(tokens, repeat=size):
            content = " ".join(selected)
            expected = " ".join(tokens[token] for token in selected)
            assert mrkdwn_as_markdown(content) == expected, content


def test_text_after_a_reference_reads_as_it_would_alone():
    # A reference ends before the text does, and the space after it is what
    # the text would otherwise start against.
    tokens = ("*", "_", "~", "a", " ", "日", "\n")
    leads = ("<@U1> ", "<#C1|_x_> ", "<!here> ")
    for length in range(6):
        for body in map("".join, product(tokens, repeat=length)):
            converted = mrkdwn_as_markdown(body)
            for lead in leads:
                assert mrkdwn_as_markdown(lead + body) == lead + converted, (lead, body)


def test_a_marker_next_to_a_backtick_nothing_closes_is_read_as_slack_draws_it():
    # Literal where it opens right after the backtick (measured 2026-11-23).
    # Where it closes right before one, literal for `*` and `~` and italic for
    # `_` (measured 2026-11-24).
    markers = (("*", "**", False), ("~", "~~", False), ("_", "*", True))
    for (marker, markdown, closes), word, lead, tail in product(
        markers, ("b", "two words", "日本語"), ("", "x ", "\n"), ("", " x", ".")
    ):
        span = f"{marker}{word}{marker}"
        shown = f"{markdown}{word}{markdown}"
        opened = f"{lead}`{span}{tail}"
        assert _mrkdwn_styles(opened) == opened
        assert _mrkdwn_styles(f"{lead}{span}`{tail}") == (
            f"{lead}{shown if closes else span}`{tail}"
        )
        # Away from the backtick, it is formatting.
        for before in ("`a ", "``` ", "`x``y "):
            assert _mrkdwn_styles(f"{before}{span}{tail}") == (f"{before}{shown}{tail}")


def test_a_marker_with_nothing_to_pair_with_is_left_as_written():
    for marker, before, after, tail in product(
        "*_~",
        ("", "src/", "a ", "日本語", "2*3*4 and "),
        ("", ".py", " b", "c"),
        ("", " d\n"),
    ):
        text = f"{before}{marker}{after}{tail}"
        assert _mrkdwn_styles(text) == text
