# Docker And Local Deployment

## Services

MVP has one service:

- `telegram-paper-reader-bot`

It uses Telegram long polling and does not need to expose a host port.

## Required Files

- `Dockerfile`
- `docker-compose.yml`
- `.env.example`
- `config/config.example.yaml`
- `README.md`

## Volumes

| Host path | Container path | Purpose |
|---|---|---|
| `./data/inbox` | `/app/data/inbox` | User PDF inbox |
| `./data/papers` | `/app/data/papers` | Canonical PDF storage |
| `./data/extracted` | `/app/data/extracted` | Rendered figures and pages |
| `./data/db` | `/app/data/db` | SQLite database |
| `./data/logs` | `/app/data/logs` | Logs |
| `./config` | `/app/config` | Config file |

## Environment Variables

- `TELEGRAM_BOT_TOKEN`
- `ALLOWED_TELEGRAM_USER_IDS`
- `APP_ENV`
- `TZ`
- `DATABASE_PATH`
- `CONFIG_PATH`
- `LOG_LEVEL`

## NAS Notes

SQLite on network filesystems can have locking issues. For NAS deployment:

- Prefer keeping `data/db` on a reliable local Docker volume if possible.
- Store large PDFs and extracted images on NAS if needed.
- Document UID/GID permissions.
- Ensure backups include database, papers, and extracted images.

