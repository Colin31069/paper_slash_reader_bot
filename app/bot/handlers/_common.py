from __future__ import annotations

from typing import Any, cast

from telegram import Update
from telegram.ext import ContextTypes

from app.config import Settings
from app.storage import Database
from app.storage.records import UserRecord
from app.storage.repositories import UserRepository
from app.utils.time import utc_now_iso


def get_database(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return cast(Database, context.bot_data["database"])


def get_settings(context: ContextTypes.DEFAULT_TYPE) -> Settings:
    return cast(Settings, context.bot_data["settings"])


async def ensure_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> UserRecord | None:
    telegram_user = update.effective_user
    message = update.effective_message
    if telegram_user is None:
        if message:
            await message.reply_text("This command must be used from a Telegram user account.")
        return None

    settings = get_settings(context)
    is_allowed = settings.telegram.is_user_allowed(telegram_user.id)
    user = UserRepository(get_database(context)).upsert_from_telegram(
        telegram_user_id=telegram_user.id,
        username=telegram_user.username,
        first_name=telegram_user.first_name,
        is_allowed=is_allowed,
        now_utc=utc_now_iso(),
    )

    if not user.is_allowed and message:
        await message.reply_text(
            "This local bot is restricted. "
            f"Your Telegram user ID is {telegram_user.id}; add it to ALLOWED_TELEGRAM_USER_IDS."
        )
        return None
    return user


def command_context(context: ContextTypes.DEFAULT_TYPE) -> dict[str, Any]:
    return dict(context.bot_data)
