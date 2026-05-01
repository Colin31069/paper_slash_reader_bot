from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class SettingsError(RuntimeError):
    """Raised when required application configuration is missing or invalid."""


@dataclass(frozen=True)
class AppSettings:
    name: str
    environment: str
    log_level: str
    timezone: str


@dataclass(frozen=True)
class StorageSettings:
    database_path: Path
    inbox_dir: Path
    papers_dir: Path
    extracted_dir: Path
    logs_dir: Path
    manifests_dir: Path


@dataclass(frozen=True)
class ReadingSettings:
    default_chunking_mode: str
    default_target_words: int
    default_paragraphs_per_chunk: int


@dataclass(frozen=True)
class TelegramSettings:
    bot_token: str | None
    allowed_user_ids: tuple[int, ...]
    default_image_delivery: str
    allow_unlisted_users: bool

    def is_user_allowed(self, telegram_user_id: int) -> bool:
        if self.allow_unlisted_users:
            return True
        if not self.allowed_user_ids:
            return True
        return telegram_user_id in self.allowed_user_ids


@dataclass(frozen=True)
class PdfSettings:
    render_dpi: int
    scanned_pdf_min_chars_per_page: int


@dataclass(frozen=True)
class Settings:
    app: AppSettings
    storage: StorageSettings
    reading: ReadingSettings
    telegram: TelegramSettings
    pdf: PdfSettings


def load_settings(*, require_token: bool = True) -> Settings:
    _load_dotenv_file(Path(".env"))
    config = _load_yaml_config(_resolve_config_path())

    token = _env_str("TELEGRAM_BOT_TOKEN", None)
    if require_token and not token:
        raise SettingsError("TELEGRAM_BOT_TOKEN is required to start the Telegram bot.")

    allowed_user_ids = _parse_allowed_user_ids(_env_str("ALLOWED_TELEGRAM_USER_IDS", ""))
    app_env = _env_str("APP_ENV", _get(config, "app.environment", "local")) or "local"
    timezone = _env_str("TZ", "UTC") or "UTC"
    log_level = (_env_str("LOG_LEVEL", "INFO") or "INFO").upper()

    return Settings(
        app=AppSettings(
            name=str(_get(config, "app.name", "telegram-paper-reader-bot")),
            environment=app_env,
            log_level=log_level,
            timezone=timezone,
        ),
        storage=StorageSettings(
            database_path=_path_setting("DATABASE_PATH", _get(config, "storage.database_path", "data/db/app.sqlite3")),
            inbox_dir=_path_setting("INBOX_DIR", _get(config, "storage.inbox_dir", "data/inbox")),
            papers_dir=_path_setting("PAPERS_DIR", _get(config, "storage.papers_dir", "data/papers")),
            extracted_dir=_path_setting("EXTRACTED_DIR", _get(config, "storage.extracted_dir", "data/extracted")),
            logs_dir=_path_setting("LOGS_DIR", _get(config, "storage.logs_dir", "data/logs")),
            manifests_dir=_path_setting("MANIFESTS_DIR", _get(config, "storage.manifests_dir", "data/manifests")),
        ),
        reading=ReadingSettings(
            default_chunking_mode=str(_get(config, "reading.default_chunking_mode", "target_words")),
            default_target_words=int(_get(config, "reading.default_target_words", 300)),
            default_paragraphs_per_chunk=int(_get(config, "reading.default_paragraphs_per_chunk", 2)),
        ),
        telegram=TelegramSettings(
            bot_token=token,
            allowed_user_ids=allowed_user_ids,
            default_image_delivery=str(_get(config, "telegram.default_image_delivery", "document")),
            allow_unlisted_users=bool(_get(config, "telegram.allow_unlisted_users", False)),
        ),
        pdf=PdfSettings(
            render_dpi=int(_get(config, "pdf.render_dpi", 220)),
            scanned_pdf_min_chars_per_page=int(_get(config, "pdf.scanned_pdf_min_chars_per_page", 50)),
        ),
    )


def _resolve_config_path() -> Path:
    configured = os.getenv("CONFIG_PATH")
    if configured:
        path = Path(configured)
        if path.exists():
            return path
        fallback = path.with_name("config.example.yaml")
        if fallback.exists():
            return fallback
        return path

    local_example = Path("config/config.example.yaml")
    if local_example.exists():
        return local_example
    return Path("/app/config/config.example.yaml")


def _load_yaml_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    try:
        import yaml
    except ImportError:
        return _load_simple_yaml_mapping(path)

    with path.open("r", encoding="utf-8") as config_file:
        loaded = yaml.safe_load(config_file) or {}
    if not isinstance(loaded, dict):
        raise SettingsError(f"Config file must contain a YAML mapping: {path}")
    return loaded


def _load_simple_yaml_mapping(path: Path) -> dict[str, Any]:
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]

    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if ":" not in stripped:
            raise SettingsError(f"Unsupported YAML line {line_number} in {path}: {raw_line}")

        key, raw_value = stripped.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()

        while stack and indent <= stack[-1][0]:
            stack.pop()
        if not stack:
            raise SettingsError(f"Invalid indentation on line {line_number} in {path}")

        parent = stack[-1][1]
        if not raw_value:
            nested: dict[str, Any] = {}
            parent[key] = nested
            stack.append((indent, nested))
            continue
        parent[key] = _parse_simple_yaml_scalar(raw_value)

    return root


def _parse_simple_yaml_scalar(raw_value: str) -> Any:
    value = raw_value.strip().strip('"').strip("'")
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        return int(value)
    except ValueError:
        return value


def _get(config: dict[str, Any], dotted_key: str, default: Any) -> Any:
    current: Any = config
    for part in dotted_key.split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def _env_str(name: str, default: Any) -> str | None:
    value = os.getenv(name)
    if value is None or value == "":
        return None if default is None else str(default)
    return value


def _path_setting(env_name: str, config_value: Any) -> Path:
    env_value = _env_str(env_name, None)
    if env_value:
        return Path(env_value)
    return _localize_container_path(str(config_value))


def _localize_container_path(raw_path: str) -> Path:
    if raw_path == "/app":
        return Path(raw_path) if Path("/app").exists() else Path(".")
    if raw_path.startswith("/app/") and not Path("/app").exists():
        return Path(raw_path.removeprefix("/app/"))
    return Path(raw_path)


def _parse_allowed_user_ids(raw_value: str | None) -> tuple[int, ...]:
    if not raw_value:
        return ()

    user_ids: list[int] = []
    for item in raw_value.split(","):
        stripped = item.strip()
        if not stripped:
            continue
        try:
            user_ids.append(int(stripped))
        except ValueError as exc:
            raise SettingsError("ALLOWED_TELEGRAM_USER_IDS must be a comma-separated list of integers.") from exc
    return tuple(user_ids)


def _load_dotenv_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        os.environ[key] = value.strip().strip('"').strip("'")
