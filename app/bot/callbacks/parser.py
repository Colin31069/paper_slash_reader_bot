from __future__ import annotations

import re
from dataclasses import dataclass


MAX_CALLBACK_BYTES = 64
VALID_NAMESPACES = {"p", "r", "b", "i", "s", "cb"}
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class CallbackParseError(ValueError):
    """Raised when Telegram callback data does not match the compact grammar."""


@dataclass(frozen=True)
class ParsedCallback:
    namespace: str
    action: str
    args: tuple[str, ...]
    raw: str

    def int_arg(self, index: int) -> int:
        try:
            value = self.args[index]
        except IndexError as exc:
            raise CallbackParseError("Missing callback argument.") from exc
        if not value.isdecimal():
            raise CallbackParseError("Callback argument must be an integer.")
        return int(value)

    def str_arg(self, index: int) -> str:
        try:
            return self.args[index]
        except IndexError as exc:
            raise CallbackParseError("Missing callback argument.") from exc


def parse_callback_data(callback_data: str | None) -> ParsedCallback:
    if callback_data is None or callback_data == "":
        raise CallbackParseError("Callback data is empty.")

    try:
        byte_length = len(callback_data.encode("ascii"))
    except UnicodeEncodeError as exc:
        raise CallbackParseError("Callback data must be ASCII.") from exc

    if byte_length > MAX_CALLBACK_BYTES:
        raise CallbackParseError("Callback data is too long.")

    parts = callback_data.split(":")
    if len(parts) < 2:
        raise CallbackParseError("Callback data must include namespace and action.")

    namespace, action, *args = parts
    if namespace not in VALID_NAMESPACES:
        raise CallbackParseError("Unknown callback namespace.")
    if not _is_token(action):
        raise CallbackParseError("Invalid callback action.")
    if any(not _is_arg(arg) for arg in args):
        raise CallbackParseError("Invalid callback argument.")

    return ParsedCallback(namespace=namespace, action=action, args=tuple(args), raw=callback_data)


def _is_arg(value: str) -> bool:
    return value.isdecimal() or _is_token(value)


def _is_token(value: str) -> bool:
    return bool(value and TOKEN_PATTERN.fullmatch(value))
