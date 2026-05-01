from __future__ import annotations

from app.config import load_settings
from app.storage import Database


def main() -> None:
    settings = load_settings(require_token=False)
    database = Database(settings.storage.database_path)
    database.initialize()
    print(f"Initialized SQLite database at {settings.storage.database_path}")


if __name__ == "__main__":
    main()
