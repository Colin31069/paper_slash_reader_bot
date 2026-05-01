from __future__ import annotations

import pytest

from app.bot.callbacks import CallbackParseError, parse_callback_data


def test_parse_required_next_callback():
    callback = parse_callback_data("r:n:12:34:2")

    assert callback.namespace == "r"
    assert callback.action == "n"
    assert callback.args == ("12", "34", "2")
    assert callback.int_arg(0) == 12


def test_parse_rejects_unknown_namespace():
    with pytest.raises(CallbackParseError):
        parse_callback_data("x:n:1")


def test_parse_rejects_non_ascii():
    with pytest.raises(CallbackParseError):
        parse_callback_data("r:n:紙")


def test_parse_rejects_too_long_data():
    with pytest.raises(CallbackParseError):
        parse_callback_data("r:" + "a" * 64)
