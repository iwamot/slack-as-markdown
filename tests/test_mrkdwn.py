from __future__ import annotations

from itertools import product

from slack_as_markdown._convert import (
    _mrkdwn_styles,
    _unescape,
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


def test_mrkdwn_code_preserves_literal_links_and_formatting():
    bodies = (
        "<https://example.com/_a_/>",
        "<https://example.com/*a*/|*label*>",
        "*bold* _italic_ ~strike~",
        "a < b && b > c",
        "literal &lt; and &amp;",
        "<https://example.com/a>\n*literal*",
        "*text*, _text_ and ~text~",
        "if 4*q + r - t < n*t:\n    q, r = 10*q, 10*(r-n*t)",
    )
    for body, (opening, closing), (before, shown_before), (
        after,
        shown_after,
    ) in product(
        bodies,
        (("`", "`"), ("```\n", "\n```"), ("```python\n", "\n```")),
        (("", ""), ("*before* ", "**before** "), ("日本語 ", "日本語 ")),
        (("", ""), (" _after_", " *after*")),
    ):
        if opening == "`" and "\n" in body:
            continue
        escaped = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        wires = [escaped]
        if "&" not in body:
            wires.append(body)
        expected = f"{shown_before}{opening}{body}{closing}{shown_after}"
        for wire in wires:
            text = f"{before}{opening}{wire}{closing}{after}"
            assert mrkdwn_as_markdown(text) == expected, text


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
