from __future__ import annotations

from telegram import InlineKeyboardMarkup

from app.bot.keyboards import main_menu_keyboard, paper_actions_keyboard, reading_keyboard, settings_keyboard


def test_keyboard_callback_data_stays_within_telegram_limit():
    keyboards = [
        main_menu_keyboard(),
        paper_actions_keyboard(123),
        reading_keyboard(paper_id=123, chunk_id=456, progress_version=7),
        settings_keyboard(),
    ]

    for keyboard in keyboards:
        for callback_data in _callback_data(keyboard):
            assert callback_data is not None
            assert len(callback_data.encode("ascii")) <= 64


def _callback_data(keyboard: InlineKeyboardMarkup) -> list[str | None]:
    return [button.callback_data for row in keyboard.inline_keyboard for button in row]
