# Data Model

SQLite is the formal source of truth.

## Core Tables

| Table | Purpose |
|---|---|
| `users` | Telegram users and access control |
| `files` | Source PDFs, hashes, import and parse status |
| `papers` | Parsed paper records |
| `chunks` | Original-text reading chunks |
| `figures` | Figures, tables, page renders, captions |
| `chunk_figures` | Relations between chunks and figures/tables |
| `reading_sessions` | Active and historical reading sessions |
| `user_progress` | Per-user, per-paper current progress |
| `chunk_reads` | Per-user read markers for chunks |
| `bookmarks` | Per-user bookmarked chunks |
| `settings` | Per-user reading preferences |
| `callback_tokens` | Optional short callback token mapping |

## Required Constraints

- `users.telegram_user_id` must be unique.
- `files.file_hash` must be unique.
- `papers.file_id` must be unique.
- `chunks` must be unique by `(paper_id, chunk_index)`.
- `user_progress` must be unique by `(user_id, paper_id)`.
- `chunk_reads` must be unique by `(user_id, chunk_id)`.
- `bookmarks` must be unique by `(user_id, chunk_id)`.

## Status Values

### File Import Status

- `seen`
- `not_imported`
- `importing`
- `imported`
- `duplicate`
- `failed`

### Parse Status

- `pending`
- `parsing`
- `parsed`
- `failed`
- `unsupported_scanned`

### Reading Status

- `unread`
- `reading`
- `completed`

### Session Status

- `active`
- `stopped`
- `completed`

## Recommended Initial Schema Fields

### `files`

- `id`
- `original_filename`
- `normalized_filename`
- `source_type`
- `file_path`
- `file_hash`
- `file_size`
- `telegram_file_id`
- `telegram_file_unique_id`
- `imported_at`
- `last_seen_at`
- `import_status`
- `parse_status`
- `linked_paper_id`
- `error_message`

### `papers`

- `id`
- `file_id`
- `title`
- `short_title`
- `authors_text`
- `total_pages`
- `total_chunks`
- `parse_status`
- `parse_warnings`
- `created_at`
- `parsed_at`

### `chunks`

- `id`
- `paper_id`
- `chunk_index`
- `chunk_type`
- `section_title`
- `subsection_title`
- `page_start`
- `page_end`
- `original_text`
- `previous_chunk_id`
- `next_chunk_id`
- `word_count`
- `char_count`

### `figures`

- `id`
- `paper_id`
- `asset_type`
- `figure_label`
- `page_number`
- `image_path`
- `caption_text`
- `inserted_after_chunk_id`
- `extraction_method`
- `confidence_score`

## Migration Rule

MVP may use SQL migration files in `app/storage/migrations/`. Do not mutate schema ad hoc from handlers.

