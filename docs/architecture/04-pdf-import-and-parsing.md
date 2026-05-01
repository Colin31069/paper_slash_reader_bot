# PDF Import And Parsing

## Import Sources

### Telegram Upload

1. User sends a PDF document to the bot.
2. Bot validates access and file type.
3. Bot downloads the file if it is within Telegram limits.
4. Bot stores the raw upload temporarily.
5. Bot computes SHA-256.
6. Bot checks duplicate status by `files.file_hash`.
7. Bot copies the file into canonical storage under `data/papers/`.
8. Bot creates or updates `files`.
9. Bot invokes the parsing pipeline.

Phase 5 implementation note: Telegram uploads are downloaded to `data/papers/.uploads/{user_id}/` first, then the shared import service copies the file to the canonical hash-prefixed path under `data/papers/`.

### Local Inbox

1. User places PDF files in `data/inbox/`.
2. User runs `/scan`.
3. Scanner walks the inbox recursively.
4. Scanner computes SHA-256 for each PDF.
5. Scanner updates `files`.
6. User runs `/import` and selects a file.
7. Import service copies the file to canonical storage and invokes the parser.

Phase 5 implementation note: `/scan` may also write a human-readable snapshot under `data/manifests/`. This snapshot is not used for runtime decisions; SQLite remains the source of truth.

## Current Parser Pipeline

The import pipeline invokes `ParserPipeline` by default. It extracts text blocks,
sections, paragraphs, captions, and rendered page assets through PyMuPDF, then
hands the original text to the chunker and figure matcher.

`PendingParserPipeline` remains available only as a test or development stub.

## Parser Output

The PDF parser should produce:

- Title candidate.
- Page count.
- Ordered text blocks.
- Section title candidates.
- Subsection title candidates.
- Paragraphs.
- Page numbers.
- Caption candidates.
- Figure/table label candidates.
- Parse warnings.

## Reading Order Heuristic

For each page:

1. Extract text blocks with bounding boxes.
2. Remove likely headers and footers from the main reading flow.
3. Detect whether the page is single-column or double-column.
4. For single-column pages, sort by `y0`, then `x0`.
5. For double-column pages, sort left column top-to-bottom, then right column top-to-bottom.
6. Keep captions as metadata candidates instead of forcing them into the main text flow.

## Scanned PDF Detection

If the first pages contain too little extractable text, mark the file as:

- `parse_status = unsupported_scanned`

Do not add OCR in MVP.

If a PDF is not scanned-like but still produces no readable paragraphs, mark it
as `parse_status = failed` with a short stored error message. Do not leave the
paper in `parsing`.

## Section Detection Heuristics

Use a conservative combination of:

- Font size relative to body text.
- Bold flags if available.
- Numbering patterns such as `1 Introduction`, `2.1 Method`.
- Short line length.
- Position and spacing.

If uncertain, treat the text as a paragraph.
