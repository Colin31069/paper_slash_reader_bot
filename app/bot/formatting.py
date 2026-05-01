from __future__ import annotations

from collections.abc import Iterable


def format_reply(title: str, lines: Iterable[str] = ()) -> str:
    body = "\n".join(line for line in lines if line is not None)
    if not body:
        return title
    return f"{title}\n\n{body}"


def format_command_help() -> str:
    return format_reply(
        "Local Telegram Paper Reader commands",
        [
            "/start - register this Telegram user",
            "/scan - scan the local PDF inbox",
            "/import - show local files ready for import",
            "/papers - list imported papers",
            "/read - continue the active reading session",
            "/progress - show current reading progress",
            "/settings - show reading settings",
            "/help - show commands and product boundaries",
            "",
            "Boundary: this bot preserves original paper wording. It does not summarize, translate, explain, crawl, recommend, or interpret figures.",
        ],
    )


def format_not_ready(feature: str, phase: str) -> str:
    return format_reply(
        feature,
        [
            f"{feature} is wired into the Telegram command shell.",
            f"The underlying workflow is scheduled for {phase}.",
        ],
    )
