"""Read a Slack message as Markdown."""

from __future__ import annotations

from slack_as_markdown._convert_logic import (
    attachments_as_markdown,
    blocks_as_markdown,
    message_as_markdown,
    mrkdwn_as_markdown,
)

try:
    from slack_as_markdown._version import __version__
except ImportError:
    __version__ = "0.0.0+unknown"

__all__ = [
    "__version__",
    "attachments_as_markdown",
    "blocks_as_markdown",
    "message_as_markdown",
    "mrkdwn_as_markdown",
]
