# Shared Contracts

## Purpose

This document is the shared interface contract for all implementation agents.

When multiple agents work in parallel, they must use this document as the common source of truth for:

- Domain status values.
- State transitions.
- Callback data format.
- Database repository interfaces.
- Parser stub input and output.
- Chunker input and output.
- Figure and caption service input and output.
- Service result and error conventions.

If implementation needs to change one of these contracts, update this document first or in the same change.

## Authority And Versioning

- Contract version: `0.1.0`.
- The contracts in this file are authoritative over examples in older task prompts.
- Keep enum values lowercase snake case.
- Keep DTO field names snake case.
- Keep database IDs as integers.
- Keep all stored timestamps as UTC ISO-8601 strings.
- Render timestamps to the user's configured timezone only at the Telegram presentation layer.

## Primitive Conventions

| Concept | Contract |
|---|---|
| Database ID | `int`, positive, SQLite row ID |
| Telegram user ID | `int` |
| File hash | SHA-256 lowercase hex string |
| Timestamp | UTC ISO-8601 string, e.g. `2026-05-01T12:34:56Z` |
| Container path | Absolute path inside container, e.g. `/app/data/papers/...` |
| Host path | Never store as formal state unless needed for debug |
| Text encoding | UTF-8 |
| JSON fields in SQLite | Store compact JSON text, not Python repr |
| Booleans in SQLite | `0` or `1` |
| Page numbers | 1-based PDF page index |
| Chunk index | 1-based per paper |

## Domain Enums

### `SourceType`

```text
telegram_upload
local_inbox
manual_seed
```

### `FileImportStatus`

```text
seen
not_imported
importing
imported
duplicate
failed
```

### `ParseStatus`

```text
pending
parsing
parsed
failed
unsupported_scanned
```

### `ReadingStatus`

```text
unread
reading
completed
```

### `SessionStatus`

```text
active
stopped
completed
```

### `ChunkType`

```text
text
long_paragraph_split
table_text
appendix
front_matter
references
```

### `AssetType`

```text
figure
table
page
unknown
```

### `ExtractionMethod`

```text
embedded_image
page_crop
page_render
table_crop
none
```

### `FigureRelationType`

```text
referenced
proximity
manual
fallback_page
```

### `ChunkingMode`

```text
paragraph_count
target_words
```

### `ImageDelivery`

```text
document
photo
```

### `ParserWarningCode`

```text
low_text_density
possible_scanned_pdf
possible_two_column_order_uncertain
section_detection_uncertain
caption_detection_uncertain
figure_crop_failed
table_detection_failed
```

## State Model

### File And Parse Lifecycle

```mermaid
stateDiagram-v2
  [*] --> seen
  seen --> not_imported
  not_imported --> importing
  importing --> imported
  importing --> failed
  seen --> duplicate
  imported --> pending
  pending --> parsing
  parsing --> parsed
  parsing --> failed
  parsing --> unsupported_scanned
```

Rules:

- `files.file_hash` is the duplicate detection key.
- `duplicate` means this scanned or uploaded file has the same hash as an existing file.
- `imported` means the PDF exists in canonical storage under `data/papers`.
- `parsed` means `papers`, `chunks`, and any discovered figure metadata have been persisted.
- `unsupported_scanned` means OCR would be needed, but OCR is not in MVP.

### Reading Lifecycle

```mermaid
stateDiagram-v2
  [*] --> unread
  unread --> reading
  reading --> completed
  completed --> reading: restart_from_beginning
  reading --> unread: delete_reading_record
  completed --> unread: delete_reading_record
```

Rules:

- Reading status is per user and per paper.
- `chunks` are global per paper.
- Read state is stored in `chunk_reads`.
- Current position is stored in `user_progress.current_chunk_id`.
- A paper with parse status other than `parsed` must not enter reading mode.

### Active Session Rule

MVP should keep at most one active reading session per user.

When a user starts or resumes another paper:

1. Stop the previous active session.
2. Create or resume the selected paper session.
3. Update `reading_sessions.status`.

## Callback Data Contract

Telegram callback data must stay within 1 to 64 bytes.

### Grammar

```text
callback_data = namespace ":" action [ ":" arg ]*
namespace     = "p" | "r" | "b" | "i" | "s" | "cb"
action        = short ascii token
arg           = base10 integer or short ascii token
```

### Namespaces

| Namespace | Meaning |
|---|---|
| `p` | Paper actions |
| `r` | Reading actions |
| `b` | Bookmark actions |
| `i` | Import actions |
| `s` | Settings actions |
| `cb` | DB-backed callback token |

### Required Callback Formats

| Action | Format | Meaning |
|---|---|---|
| Open paper | `p:o:{paper_id}` | Show paper detail |
| Start paper | `p:s:{paper_id}` | Start or resume paper |
| Restart paper | `p:rs:{paper_id}` | Reset user progress |
| Reparse paper | `p:rp:{paper_id}` | Re-run parser pipeline |
| Delete reading record | `p:dr:{paper_id}` | Delete user progress only |
| Next chunk | `r:n:{paper_id}:{chunk_id}:{version}` | Mark read and advance |
| Previous chunk | `r:p:{paper_id}:{chunk_id}` | Show previous chunk |
| Show progress | `r:g:{paper_id}` | Show progress |
| Stop reading | `r:x:{paper_id}` | Stop active session |
| Toggle bookmark | `b:t:{chunk_id}` | Add or remove bookmark |
| List bookmarks | `b:l:{paper_id}` | List bookmarks |
| Import file | `i:f:{file_id}` | Import scanned local file |
| Open settings | `s:o` | Show settings |
| Set chunk mode | `s:cm:{mode_code}` | Set chunking mode |
| Set chunk value | `s:cv:{value}` | Set paragraphs or words |
| Set image delivery | `s:id:{delivery_code}` | Set image delivery |
| Token fallback | `cb:{token}` | Resolve action from DB |

### Short Codes

| Field | Code | Value |
|---|---|---|
| chunking mode | `pc` | `paragraph_count` |
| chunking mode | `tw` | `target_words` |
| image delivery | `doc` | `document` |
| image delivery | `ph` | `photo` |

### Callback Token Contract

Use `callback_tokens` only when a compact callback cannot fit.

Payload shape:

```json
{
  "namespace": "paper",
  "action": "example_action",
  "args": {
    "paper_id": 1
  }
}
```

Rules:

- Token should be random URL-safe ASCII.
- Token should expire.
- Token must be scoped to `user_id`.
- Expired or wrong-user tokens must fail safely.

## Service Result Contract

Services should return explicit result objects rather than raw tuples.

Recommended shape:

```python
@dataclass(frozen=True)
class ServiceResult[T]:
    ok: bool
    value: T | None = None
    error: AppError | None = None
```

Error shape:

```python
@dataclass(frozen=True)
class AppError:
    code: str
    message: str
    details: dict[str, object] | None = None
```

Rules:

- `message` should be safe to show in logs.
- Telegram user-facing text may be shorter than `message`.
- Do not store Python exceptions directly in SQLite.
- Store `error.code` and a short `error.message` in status rows when relevant.

## Database Interface Contract

Repository methods below are the expected shared interface. Implementations may add helper methods, but should not bypass these from bot handlers.

### `Database`

```python
class Database:
    def connect(self) -> None: ...
    def close(self) -> None: ...
    def initialize(self) -> None: ...
    def transaction(self) -> ContextManager[sqlite3.Connection]: ...
    def read_connection(self) -> sqlite3.Connection: ...
```

Rules:

- `initialize` applies migrations or creates the initial schema.
- Every connection must enable `PRAGMA foreign_keys = ON`.
- Startup should attempt `PRAGMA journal_mode = WAL`.
- Write operations that update multiple tables must use `transaction`.
- Repository methods may accept a transaction connection when needed.

### Record DTO Rule

`UserRecord`, `FileRecord`, `PaperRecord`, `ChunkRecord`, `FigureRecord`, `UserProgressRecord`, `BookmarkRecord`, and `SettingsRecord` should mirror database rows with typed fields.

Rules:

- Keep record field names aligned with table column names.
- Do not expose raw SQLite rows outside the storage layer.
- Bot handlers should receive service view objects, not raw records, unless the handler is a thin admin/debug command.

### `UserRepository`

```python
def upsert_from_telegram(
    telegram_user_id: int,
    username: str | None,
    first_name: str | None,
    is_allowed: bool,
    now_utc: str,
) -> UserRecord: ...

def get_by_telegram_id(telegram_user_id: int) -> UserRecord | None: ...
```

### `FileRepository`

```python
def get_by_hash(file_hash: str) -> FileRecord | None: ...

def get_by_id(file_id: int) -> FileRecord | None: ...

def create_seen_file(
    source_type: str,
    original_filename: str,
    normalized_filename: str,
    file_path: str,
    file_hash: str,
    file_size: int,
    last_seen_at: str,
) -> FileRecord: ...

def mark_duplicate(
    file_id: int,
    linked_paper_id: int | None,
    now_utc: str,
) -> None: ...

def mark_importing(file_id: int, now_utc: str) -> None: ...

def mark_imported(
    file_id: int,
    canonical_file_path: str,
    linked_paper_id: int | None,
    now_utc: str,
) -> None: ...

def mark_parse_status(
    file_id: int,
    parse_status: str,
    error_message: str | None,
    now_utc: str,
) -> None: ...
```

### `PaperRepository`

```python
def create_paper_from_parse(
    file_id: int,
    title: str,
    short_title: str,
    authors_text: str | None,
    total_pages: int,
    parse_status: str,
    parse_warnings_json: str | None,
    now_utc: str,
) -> PaperRecord: ...

def get_by_id(paper_id: int) -> PaperRecord | None: ...

def get_by_file_id(file_id: int) -> PaperRecord | None: ...

def list_for_user_with_progress(user_id: int) -> list[PaperProgressView]: ...

def update_total_chunks(paper_id: int, total_chunks: int) -> None: ...

def mark_parse_status(
    paper_id: int,
    parse_status: str,
    parse_warnings_json: str | None,
    now_utc: str,
) -> None: ...
```

### `ChunkRepository`

```python
def replace_chunks_for_paper(
    paper_id: int,
    chunks: list[ChunkCreate],
) -> list[ChunkRecord]: ...

def get_by_id(chunk_id: int) -> ChunkRecord | None: ...

def get_by_index(paper_id: int, chunk_index: int) -> ChunkRecord | None: ...

def get_first_chunk(paper_id: int) -> ChunkRecord | None: ...

def get_next_chunk(chunk_id: int) -> ChunkRecord | None: ...

def get_previous_chunk(chunk_id: int) -> ChunkRecord | None: ...
```

### `FigureRepository`

```python
def replace_figures_for_paper(
    paper_id: int,
    figures: list[FigureCreate],
) -> list[FigureRecord]: ...

def replace_chunk_figure_links(
    links: list[ChunkFigureCreate],
) -> None: ...

def list_for_chunk(chunk_id: int) -> list[FigureRecord]: ...

def list_for_paper(paper_id: int) -> list[FigureRecord]: ...
```

### `ProgressRepository`

```python
def get_progress(user_id: int, paper_id: int) -> UserProgressRecord | None: ...

def ensure_progress(
    user_id: int,
    paper_id: int,
    first_chunk_id: int,
    settings_snapshot: ProgressSettingsSnapshot,
    now_utc: str,
) -> UserProgressRecord: ...

def mark_read_and_advance(
    user_id: int,
    paper_id: int,
    callback_chunk_id: int,
    callback_version: int,
    now_utc: str,
) -> AdvanceResult: ...

def reset_progress(
    user_id: int,
    paper_id: int,
    first_chunk_id: int,
    now_utc: str,
) -> UserProgressRecord: ...

def delete_progress(user_id: int, paper_id: int) -> None: ...
```

`mark_read_and_advance` must be transaction-safe and idempotent.

### `BookmarkRepository`

```python
def toggle_bookmark(
    user_id: int,
    paper_id: int,
    chunk_id: int,
    now_utc: str,
) -> BookmarkToggleResult: ...

def list_for_paper(user_id: int, paper_id: int) -> list[BookmarkRecord]: ...
```

### `SettingsRepository`

```python
def get_or_create(user_id: int) -> SettingsRecord: ...

def update_chunking(
    user_id: int,
    chunking_mode: str,
    paragraphs_per_chunk: int | None,
    target_words: int | None,
) -> SettingsRecord: ...

def update_image_delivery(user_id: int, image_delivery: str) -> SettingsRecord: ...
```

## Parser Stub I/O Contract

The parser must be callable without Telegram context.

### Input

```python
@dataclass(frozen=True)
class ParseRequest:
    file_id: int
    paper_id: int | None
    pdf_path: str
    original_filename: str
    file_hash: str
    output_dir: str
    render_dpi: int
```

Rules:

- `pdf_path` is the canonical PDF path inside the container.
- `output_dir` is where rendered figures/pages may be written.
- Parser must not access Telegram APIs.
- Parser must not write database rows directly in MVP unless coordinated through import service.

### Output

```python
@dataclass(frozen=True)
class ParseResult:
    title: str
    short_title: str
    authors_text: str | None
    total_pages: int
    paragraphs: list[ParsedParagraph]
    captions: list[ParsedCaption]
    page_assets: list[ParsedPageAsset]
    warnings: list[ParserWarning]
    is_scanned_like: bool
```

```python
@dataclass(frozen=True)
class ParsedParagraph:
    paragraph_index: int
    text: str
    page_start: int
    page_end: int
    section_title: str | None
    subsection_title: str | None
    bbox_json: str | None
    reading_order: int
```

```python
@dataclass(frozen=True)
class ParsedCaption:
    caption_index: int
    label: str | None
    asset_type: str
    caption_text: str
    page_number: int
    bbox_json: str | None
    confidence_score: float
```

```python
@dataclass(frozen=True)
class ParsedPageAsset:
    asset_index: int
    asset_type: str
    page_number: int
    image_path: str | None
    bbox_json: str | None
    extraction_method: str
    confidence_score: float
```

```python
@dataclass(frozen=True)
class ParserWarning:
    code: str
    message: str
    page_number: int | None = None
    details: dict[str, object] | None = None
```

### Parser Failure Contract

Parser failures should return or raise an application-level error with:

- `code`
- `message`
- optional `details`

The import service is responsible for updating `files.parse_status` and `papers.parse_status`.

## Chunker I/O Contract

### Input

```python
@dataclass(frozen=True)
class ChunkRequest:
    paper_id: int
    paragraphs: list[ParsedParagraph]
    chunking_mode: str
    paragraphs_per_chunk: int | None
    target_words: int | None
```

### Output

```python
@dataclass(frozen=True)
class ChunkPlan:
    chunks: list[ChunkCreate]
```

```python
@dataclass(frozen=True)
class ChunkCreate:
    paper_id: int
    chunk_index: int
    chunk_type: str
    section_title: str | None
    subsection_title: str | None
    page_start: int
    page_end: int
    original_text: str
    previous_chunk_index: int | None
    next_chunk_index: int | None
    word_count: int
    char_count: int
```

Rules:

- Chunker must not summarize, translate, explain, or rewrite.
- Chunker may normalize whitespace caused by PDF extraction.
- Chunker should avoid sentence splits unless the paragraph is too long for Telegram.

## Figure Matching I/O Contract

### Input

```python
@dataclass(frozen=True)
class FigureMatchRequest:
    paper_id: int
    chunks: list[ChunkRecord]
    captions: list[ParsedCaption]
    page_assets: list[ParsedPageAsset]
    output_dir: str
```

### Output

```python
@dataclass(frozen=True)
class FigureMatchPlan:
    figures: list[FigureCreate]
    links: list[ChunkFigureCreate]
```

```python
@dataclass(frozen=True)
class FigureCreate:
    paper_id: int
    asset_type: str
    figure_label: str | None
    page_number: int
    image_path: str | None
    caption_text: str | None
    inserted_after_chunk_id: int | None
    extraction_method: str
    confidence_score: float
```

```python
@dataclass(frozen=True)
class ChunkFigureCreate:
    chunk_id: int
    figure_id: int | None
    figure_label: str | None
    relation_type: str
    confidence_score: float
    insertion_order: int
```

Rules:

- Matching must never invent image explanations.
- Low-confidence matches must be stored with low confidence.
- If no reliable match exists, do not force insertion.
- Full-page renders are valid fallback assets.

## Import Pipeline Contract

The import pipeline coordinates scanner/upload, parser, chunker, figure matcher, and repositories.

```python
def import_pdf(import_request: ImportRequest) -> ServiceResult[ImportResult]: ...
```

```python
@dataclass(frozen=True)
class ImportRequest:
    source_type: str
    source_path: str
    original_filename: str
    telegram_file_id: str | None
    telegram_file_unique_id: str | None
    user_id: int | None
```

```python
@dataclass(frozen=True)
class ImportResult:
    file_id: int
    paper_id: int | None
    file_hash: str
    import_status: str
    parse_status: str
    title: str | None
    total_chunks: int | None
    total_figures: int | None
    duplicate_of_paper_id: int | None
```

Rules:

- Import must be idempotent by file hash.
- Canonical PDF storage path should be derived from hash and normalized filename.
- Parser, chunker, and figure matcher should be replaceable modules.

## Reading Service Contract

```python
def start_or_resume(user_id: int, paper_id: int, now_utc: str) -> ServiceResult[ChunkView]: ...

def mark_read_and_next(
    user_id: int,
    paper_id: int,
    chunk_id: int,
    version: int,
    now_utc: str,
) -> ServiceResult[AdvanceView]: ...

def previous_chunk(user_id: int, paper_id: int, chunk_id: int) -> ServiceResult[ChunkView]: ...

def get_progress_view(user_id: int, paper_id: int) -> ServiceResult[ProgressView]: ...
```

```python
@dataclass(frozen=True)
class ChunkView:
    paper_id: int
    paper_short_title: str
    chunk_id: int
    chunk_index: int
    total_chunks: int
    section_title: str | None
    subsection_title: str | None
    page_start: int
    page_end: int
    original_text: str
    progress_version: int
    related_figures: list[FigureRecord]
```

```python
@dataclass(frozen=True)
class AdvanceView:
    status: str
    current_chunk: ChunkView | None
    completed: bool
    duplicate_or_stale_callback: bool
```

Rules:

- `mark_read_and_next` is the only service method that advances reading progress.
- Stale callbacks must not advance.
- Previous chunk does not remove read marks.

## Telegram Message Formatting Contract

### Text Chunk Template

```text
Paper: {paper_short_title}
Section: {section_title}
Subsection: {subsection_title}
Chunk {chunk_index} / {total_chunks}
Page {page_start}-{page_end}

{original_text}
```

Omit empty section or subsection lines.

### Figure Caption Template

```text
{figure_label}
Paper: {paper_short_title}
Page: {page_number}
```

If full caption does not fit in Telegram caption, send the original caption as a separate text message:

```text
Caption:
{caption_text}
```

## Implementation Placement

Recommended implementation locations:

| Contract Area | Suggested Path |
|---|---|
| Enums and DTOs | `app/contracts/` |
| Repository interfaces | `app/storage/repositories/` |
| Callback parser | `app/bot/callbacks/` |
| Parser DTO usage | `app/parser/` |
| Chunker DTO usage | `app/chunker/` |
| Figure DTO usage | `app/figures/` |
| Service result and errors | `app/contracts/results.py` or `app/utils/errors.py` |

Agents may choose slightly different file names, but must preserve the field names and semantics in this document.
