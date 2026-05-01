# Product Boundaries

## What This Project Is

This project is an original-text paper reading bot. It reduces the amount of text shown at one time and turns a PDF into a Telegram conversation.

It helps the user read the original paper gradually.

## What This Project Is Not

This project is not:

- An AI summarizer.
- A translator.
- A paper explanation system.
- A question-answering system.
- A semantic search system.
- A paper recommendation system.
- A crawler or downloader.
- A web application.

## MVP Features

| Feature | MVP | Notes |
|---|---:|---|
| Dockerized local execution | Yes | Required |
| Telegram bot token config | Yes | Through `.env` |
| Telegram PDF upload | Yes | Respect Telegram file limits |
| Local folder PDF import | Yes | `data/inbox/` volume |
| Inbox scan | Yes | `/scan` |
| File hash tracking | Yes | SHA-256 |
| Multi-paper management | Yes | `/papers` |
| Status categories | Yes | unread, reading, completed, failed |
| PDF text parsing | Yes | PyMuPDF |
| Basic section detection | Yes | Heuristic |
| Paragraph detection | Yes | Heuristic |
| Original-text chunks | Yes | No rewriting |
| User chunk granularity | Yes | Paragraph count or target words |
| Telegram reading flow | Yes | Inline buttons |
| Reading progress | Yes | SQLite |
| Basic figure/table delivery | Yes | Image or rendered page |
| Original caption display | Yes | Split if too long |
| OCR | No | Future only |
| AI summary | No | Forbidden unless product changes |
| AI translation | No | Forbidden unless product changes |
| AI figure interpretation | No | Forbidden unless product changes |
| DOI/arXiv/URL import | No | Future only |
| Web UI | No | Future only |

## Future Extensions

Future work may improve:

- PDF reading order.
- Figure cropping.
- Table image detection.
- OCR as an optional local-only feature.
- NAS deployment hardening.
- Backup and restore tooling.

Future work must still preserve the original-text reading identity of the project.

