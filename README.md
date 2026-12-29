# slack-as-markdown

[![pypi](https://img.shields.io/pypi/v/slack-as-markdown.svg)](https://pypi.org/project/slack-as-markdown/)
[![python](https://img.shields.io/pypi/pyversions/slack-as-markdown.svg)](https://pypi.org/project/slack-as-markdown/)

Read a Slack message as Markdown: its rich text and other blocks, the attachments hung off it, or its mrkdwn `text` when it has nothing else. The output is meant for a reader such as an LLM, so it keeps what the message shows and leaves out how Slack stores it.

```python
from slack_as_markdown import message_as_markdown

message = {
    "type": "message",
    "text": "Release notes\n*Fixed* the login loop :tada:",
    "blocks": [
        {
            "type": "rich_text",
            "elements": [
                {
                    "type": "rich_text_header",
                    "level": 2,
                    "elements": [{"type": "text", "text": "Release notes"}],
                },
                {
                    "type": "rich_text_list",
                    "style": "bullet",
                    "indent": 0,
                    "elements": [
                        {
                            "type": "rich_text_section",
                            "elements": [
                                {"type": "text", "text": "Fixed", "style": {"bold": True}},
                                {"type": "text", "text": " the login loop "},
                                {"type": "emoji", "name": "tada", "unicode": "1f389"},
                            ],
                        }
                    ],
                },
            ],
        }
    ],
}

print(message_as_markdown(message))
```

```
## Release notes
- **Fixed** the login loop 🎉
```

## Why

A message's `text` is a summary Slack writes beside its blocks, and it loses things the blocks keep: a heading becomes a plain line, a code fence loses its language, and characters a person pasted read the same as formatting they typed. Slack's composer also turns what people type and paste into rich text blocks, so reading the blocks is reading what the message shows.

## Install

```sh
pip install slack-as-markdown
```

The package uses the standard library only.

## Usage

Pass a message as `conversations.history` or `conversations.replies` returns it:

```python
from slack_as_markdown import message_as_markdown

markdown = message_as_markdown(message)
```

`message_as_markdown` reads the blocks first, and the `text` as mrkdwn where the blocks carry nothing. The attachments come after, where Slack draws them.

The parts are available on their own too:

| Function | Reads |
|---|---|
| `message_as_markdown(message)` | A whole message |
| `blocks_as_markdown(blocks)` | A message's `blocks` |
| `attachments_as_markdown(attachments)` | A message's `attachments` |
| `mrkdwn_as_markdown(text)` | A string in Slack's mrkdwn |

Every function takes the value as Slack returns it and returns a string, empty when there is nothing to read.

## What is read

- **Rich text**: paragraphs, headings at their level, bullet and numbered lists with their nesting and numbering, checklists with what is done, quotes, with any list or code block inside them, code blocks with their language, and rules. Bold, italic, strike and code are written as Markdown; underline, which Markdown has no syntax for, is left as text.
- **Rich text elements of a kind not listed here**: read through the `fallback` Slack attaches to them, or as the words they hold.
- **Other inline elements**: a file, a canvas, a citation, a workflow or anything else with a title and a URL is written as a link. One that Slack sends as IDs only is named in brackets, such as `[file: F0123456]`. A color is written as its value, and an element of a kind Slack adds later as the words or the URL it holds.
- **Other blocks**: `header`, `section`, `context`, `markdown`, `table`, `data_table`, `data_visualization`, `image`, `video`, `divider`, `plan`, `task_card`, `actions` and `input`, and the blocks inside `container`, `layout`, `card` and `carousel`. A chart is read as its numbers: a list of a pie's segments, or a table of the series of any other chart. Buttons, menus and input fields are named in brackets, such as `[buttons: Approve | Deny]`. A block of a kind not listed here is read for the text it holds.
- **Attachments**: an app's attachment, read as its pretext, author, title, text, fields, image, footer and buttons. A message shared into another is read from the original's blocks, under its author, with a link back to it.
- **Mentions**: written in Slack's own form, such as `<@U0123456>`, `<#C0123456>` and `<!here>`, in `text` with the name after the `|` left as written. Slack sends IDs only, and an agent replying can write the same form back.
- **Dates**: written as the fallback the sender gave, or in UTC where there is none, both in rich text and in mrkdwn, where a date is `<!date^…>`.
- **Code of several lines in mrkdwn `text`**: written as a code block on lines of its own. Slack takes a word right after the opening backticks for the first line of the code, not for its language, and so does this.
- **Emoji**: an emoji in rich text is written as the character, skin tone included; an emoji a workspace added comes with no character and keeps its name, such as `:partyparrot:`. A shortcode in mrkdwn `text`, such as `:rocket:`, is left as written.
- **Characters a person typed as text**, such as `2*3*4`: written as they are, so a Markdown renderer may draw them otherwise than Slack does.
- **Files**: a message's `files` are not read. Fetch and place them yourself.

## How the shapes are known

Slack documents the structure of blocks. The tests are also checked against messages posted to Slack and read back, kept with their IDs replaced under [`tests/fixtures/observed`](tests/fixtures/observed).

## License

MIT
