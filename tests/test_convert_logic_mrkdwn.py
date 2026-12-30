from __future__ import annotations

import pytest

from slack_as_markdown._convert_logic import (
    _mrkdwn_code_block,
    _mrkdwn_date,
    _mrkdwn_link,
    _mrkdwn_span,
    _mrkdwn_styles,
    _text_styles,
    _unescape,
    _without_quote_marks,
    mrkdwn_as_markdown,
)

URL = "https://example.com/_a_"
CALC = "if 4*q + r < n*t:\n    q, r = 10*q, 10*(r-n*t)"
WIRE_CALC = "if 4*q + r &lt; n*t:\n    q, r = 10*q, 10*(r-n*t)"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", ""),
        ("2 &lt; 3 *b* _i_ ~s~", "2 < 3 **b** *i* ~~s~~"),
        # The schemes Slack makes links of.
        ("<https://example.com>", "https://example.com"),
        ("<http://example.com|the docs>", "[the docs](http://example.com)"),
        ("<mailto:a@example.com|mail us>", "[mail us](mailto:a@example.com)"),
        # Formatting reaches around links and leaves their URLs alone.
        (
            f"*see <{URL}> and <{URL}|report>*",
            f"**see {URL} and [report]({URL})**",
        ),
        (
            "_<https://example.com/*a*|a>_ ~<https://example.com/~a~>~",
            "*[a](https://example.com/*a*)* ~~https://example.com/~a~~~",
        ),
        (
            "<https://example.com/?a=_1_&amp;b=2|*a* `b`>",
            "[**a** `b`](https://example.com/?a=_1_&b=2)",
        ),
        # A reference is kept as written, with any name it has.
        ("<@U123> *b*", "<@U123> **b**"),
        ("*<@U123|_x_>*", "**<@U123|_x_>**"),
        ("<#C1|gen_eral> <#C1|_x_>", "<#C1|gen_eral> <#C1|_x_>"),
        ("<!subteam^S1|@_team_>", "<!subteam^S1|@_team_>"),
        ("<!here> <!channel> <!everyone>", "<!here> <!channel> <!everyone>"),
        # A date is what the sender calls it, or its moment.
        (
            "*due <!date^1392734382^{date} at {time}|_Feb_ 18th>*",
            "**due _Feb_ 18th**",
        ),
        (
            f"_due <!date^1392734382^{{date}}^{URL}>_",
            f"*due [2014-02-18 14:39:42 UTC]({URL})*",
        ),
        ("on <!date^-1^{date}>", "on 1969-12-31 23:59:59 UTC"),
        ("on <!date^99999999999999999999^{date}|>.", "on ."),
        # Nothing in code is formatting or a link.
        ("*b* `*c* _d_ ~e~` _i_", "**b** `*c* _d_ ~e~` *i*"),
        ("`a &lt; b &amp;&amp; c &amp;lt;`", "`a < b && c &lt;`"),
        (f"`<{URL}|*label*>`", f"`<{URL}|*label*>`"),
        ("`<!date^1392734382^{date}|x>`", "`<!date^1392734382^{date}|x>`"),
        ("日本語 ```*c* `*d*` e``` _i_", "日本語 ```*c* `*d*` e``` *i*"),
        # Code of several lines has its lines to itself.
        (f"*b* ```{WIRE_CALC}``` _i_", f"**b** \n```\n{CALC}\n```\n *i*"),
        (f"*b*\n\n```\n{WIRE_CALC}\n```\n_i_", f"**b**\n\n```\n{CALC}\n```\n*i*"),
        (f"```\n<{URL}>\n*c*```", f"```\n<{URL}>\n*c*\n```"),
        ("&gt; *b* ```*c*\nd``` _i_", "> **b** \n> ```\n> *c*\n> d\n> ```\n>  *i*"),
        # A letter or a digit next to three backticks keeps them from being
        # code. What single backticks hold is still code.
        ("a```x\ny```", "a```x\ny```"),
        ("```x\ny```é", "```x\ny```é"),
        ("1```x\n*b* ``` 語", "1```x\n**b** ``` 語"),
        ("語```*b*```", "語```*b*```"),
        ("```*b*```1", "```*b*```1"),
        # Anything else next to them does not.
        ("(```x\ny```.", "(\n```\nx\ny\n```\n."),
        ("_```x\ny```_", "_\n```\nx\ny\n```\n_"),
        ("```x```", "```x```"),
        # The last three of more backticks close the code.
        ("```x\ny`````", "```\nx\ny``\n```"),
        # Characters that could be taken for a place kept for a link.
        (f"\0literal\0 *<{URL}>* \x000\0", f"\0literal\0 **{URL}** \x000\0"),
        # Formatting reaches across no line break and into no word.
        ("*a\nb*", "*a\nb*"),
        ("snake_case_name 2*3*4", "snake_case_name 2*3*4"),
        ("\n* item\n* item", "\n* item\n* item"),
        # What is no text says nothing.
        (None, ""),
        (1, ""),
        ({"text": "a"}, ""),
        (["a"], ""),
    ],
)
def test_mrkdwn_as_markdown(text: object, expected: str):
    assert mrkdwn_as_markdown(text) == expected


NO_SPAN = {
    "code": "",
    "url": "",
    "label": "",
    "timestamp": "",
    "format": "",
    "date_url": "",
    "fallback": "",
    "reference": "",
}


@pytest.mark.parametrize(
    ("span", "before", "after", "expected"),
    [
        (
            {**NO_SPAN, "code": "```a\nb```"},
            "x ",
            " y",
            ("\n", "```\na\nb\n```", "\n"),
        ),
        ({**NO_SPAN, "code": "```a\nb```"}, "", "", ("", "```\na\nb\n```", "")),
        ({**NO_SPAN, "reference": "<@U1>"}, "x ", " y", ("", "<@U1>", "")),
        ({**NO_SPAN, "url": URL}, "x ", " y", ("", URL, "")),
        ({**NO_SPAN, "url": URL, "label": "*a*"}, "", "", ("", f"[**a**]({URL})", "")),
        (
            {**NO_SPAN, "timestamp": "0", "format": "at {time}"},
            "x ",
            " y",
            ("", "at 1970-01-01 00:00:00 UTC", ""),
        ),
        (
            {**NO_SPAN, "timestamp": "0", "fallback": "then", "date_url": URL},
            "",
            "",
            ("", f"[then]({URL})", ""),
        ),
    ],
)
def test_mrkdwn_span(
    span: dict[str, str], before: str, after: str, expected: tuple[str, str, str]
):
    assert _mrkdwn_span(span, before, after) == expected


@pytest.mark.parametrize(
    ("url", "label", "expected"),
    [
        (URL, "", URL),
        (URL, "the *docs*", f"[the **docs**]({URL})"),
        (
            "https://example.com/?a=1&amp;b=2",
            "a &lt; b",
            "[a < b](https://example.com/?a=1&b=2)",
        ),
        ("https://example.com/?a=1&amp;b=2", "", "https://example.com/?a=1&b=2"),
        ("mailto:a@example.com", "`a_b`", "[`a_b`](mailto:a@example.com)"),
    ],
)
def test_mrkdwn_link(url: str, label: str, expected: str):
    assert _mrkdwn_link(url, label) == expected


# The moment is the one Slack's documentation takes for its examples.
@pytest.mark.parametrize(
    ("timestamp", "form", "url", "fallback", "expected"),
    [
        (
            "1392734382",
            "{date} at {time}",
            "",
            "February 18th, 2014 at 6:39 AM PST",
            "February 18th, 2014 at 6:39 AM PST",
        ),
        (
            "1392734382",
            "Posted {date_num} {time_secs}",
            "",
            "",
            "Posted 2014-02-18 14:39:42 UTC",
        ),
        # Slack escapes each part; nothing in the words is formatting.
        (
            "1392734382",
            "{date}",
            "https://example.com/a^b?x=_1_&amp;y=2",
            "*Feb* 18_th_ &gt; Q&amp;A",
            "[*Feb* 18_th_ > Q&A](https://example.com/a^b?x=_1_&y=2)",
        ),
        (
            "1392734382",
            "Q&amp;A &lt; {ago}",
            URL,
            "",
            f"[Q&A < 2014-02-18 14:39:42 UTC]({URL})",
        ),
        # A moment Python cannot hold is the sender's words, or nothing.
        ("99999999999999999999", "{date}", "", "Feb 18", "Feb 18"),
        ("99999999999999999999", "{date}", "", "", ""),
        ("-" + "9" * 5000, "{date}", "", "", ""),
        ("99999999999999999999", "{date}", URL, "", URL),
    ],
)
def test_mrkdwn_date(timestamp: str, form: str, url: str, fallback: str, expected: str):
    assert _mrkdwn_date(timestamp, form, url, fallback) == expected


@pytest.mark.parametrize(
    ("code", "before", "after", "expected"),
    [
        ("```a\nb```", "", "", ("", "```\na\nb\n```", "")),
        # A word after the opening backticks is code, not a language.
        ("```python\nx = 1\n```", "", "", ("", "```\npython\nx = 1\n```", "")),
        ("```\n\n  a\n\nb\n```", "", "", ("", "```\n  a\n\nb\n```", "")),
        ("```a &lt; b\n&amp;```", "", "", ("", "```\na < b\n&\n```", "")),
        # Code holding backticks has a longer fence.
        ("```a\n``````b```", "", "", ("", "```````\na\n``````b\n```````", "")),
        # A break goes in only where the line is not the code's own.
        ("```a\nb```", "x ", " y", ("\n", "```\na\nb\n```", "\n")),
        ("```a\nb```", "x\n", "\ny", ("", "```\na\nb\n```", "")),
        # In a quote, each line has the quote's mark as it was written.
        ("```a\nb```", "&gt; ", "\ny", ("", "```\n> a\n> b\n> ```", "")),
        ("```a\nb```", "&gt;", "", ("", "```\n>a\n>b\n>```", "")),
        (
            "```a\nb```",
            "&gt;&gt;&gt; ",
            " y",
            ("", "```\n>>> a\n>>> b\n>>> ```", "\n&gt;&gt;&gt; "),
        ),
        (
            "```a\nb```",
            "&gt; x ",
            " y",
            ("\n&gt; ", "```\n> a\n> b\n> ```", "\n&gt; "),
        ),
        (
            "```\n&gt; a\n&gt; b\n&gt; ```",
            "&gt; ",
            "",
            ("", "```\n> a\n> b\n> ```", ""),
        ),
        # A quote ends with its line, and marks in code outside one are code.
        (
            "```\n&gt; a\n&gt; b```",
            "&gt; x\n",
            "",
            ("", "```\n> a\n> b\n```", ""),
        ),
    ],
)
def test_mrkdwn_code_block(
    code: str, before: str, after: str, expected: tuple[str, str, str]
):
    assert _mrkdwn_code_block(code, before, after) == expected


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("a\n&gt; b\n&gt;c\n&gt;  d\n&gt; ", "a\nb\nc\n d\n"),
        ("\n> a\n> > b", "\na\n> b"),
        # The first line follows the backticks, and has no mark to take off.
        ("&gt; a\n&gt; b", "&gt; a\nb"),
        # A line without a mark says that the marks are the code's.
        ("a\n&gt; b\nc", "a\n&gt; b\nc"),
        ("a\nb", "a\nb"),
        ("&gt; a", "&gt; a"),
        ("", ""),
    ],
)
def test_without_quote_marks(code: str, expected: str):
    assert _without_quote_marks(code) == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        # Slack escapes these three characters alone.
        ("a &lt; b &amp;&amp; c &gt; d", "a < b && c > d"),
        # An escape a person typed comes back as typed.
        ("&amp;lt; &amp;gt; &amp;amp;", "&lt; &gt; &amp;"),
        ("&quot; &#39; a; & <b>", "&quot; &#39; a; & <b>"),
        ("", ""),
    ],
)
def test_unescape(content: str, expected: str):
    assert _unescape(content) == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("*b* `*c*` *b*", "**b** `*c*` **b**"),
        ("*b* ```_c_\n_d_``` _i_", "**b** ```_c_\n_d_``` *i*"),
        ("```a `*b*` c``` *b*", "```a `*b*` c``` **b**"),
        # Formatting does not reach across code.
        ("*a ```b``` c*", "*a ```b``` c*"),
        # A backtick nothing closes opens no code.
        ("` *b* _i_", "` **b** *i*"),
        ("``` *b*", "``` **b**"),
        ("`a ` *b*", "`a ` **b**"),
        ("`a\n*b* `", "`a\n**b** `"),
        ("", ""),
    ],
)
def test_mrkdwn_styles(content: str, expected: str):
    assert _mrkdwn_styles(content) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("*b*", "**b**"),
        ("_i_", "*i*"),
        ("~s~", "~~s~~"),
        ("*two words* and _日本語_", "**two words** and *日本語*"),
        ("_*b i*_ *_b i_*", "***b i*** ***b i***"),
        ("~*_x_*~", "~~***x***~~"),
        # Punctuation may stand next to a marker.
        ("(*b*). _i_, ~s~!", "(**b**). *i*, ~~s~~!"),
        # A letter or a digit of any script may not.
        ("foo*b*bar foo_i_bar foo~s~bar", "foo*b*bar foo_i_bar foo~s~bar"),
        ("2*3*4 a1_2_ ~1~2", "2*3*4 a1_2_ ~1~2"),
        ("これは*b* *b*と _i_です", "これは*b* *b*と _i_です"),
        # Nor may another marker of the same kind.
        ("**b** __init__ ~~s~~", "**b** __init__ ~~s~~"),
        ("*b** __i_", "*b** __i_"),
        # Nor a space on its inner side.
        ("* b*", "* b*"),
        ("*b *", "*b *"),
        ("_ i_", "_ i_"),
        ("_i _", "_i _"),
        ("~ s~", "~ s~"),
        ("~s ~", "~s ~"),
        ("* * _ _ ~ ~ ** __", "* * _ _ ~ ~ ** __"),
        # Formatting ends with its line.
        ("*a\nb* _a\nb_ ~a\nb~", "*a\nb* _a\nb_ ~a\nb~"),
        # A marker with nothing to pair with is a character.
        ("src/*.py a_b ~/x *", "src/*.py a_b ~/x *"),
        # Right after a backtick no marker opens. Right before one, `_` closes
        # and `*` and `~` do not.
        ("x `*b*", "x `*b*"),
        ("x `_i_", "x `_i_"),
        ("x `~s~", "x `~s~"),
        ("*b*` x", "*b*` x"),
        ("_i_` x", "*i*` x"),
        ("~s~` x", "~s~` x"),
        ("", ""),
    ],
)
def test_text_styles(text: str, expected: str):
    assert _text_styles(text) == expected
