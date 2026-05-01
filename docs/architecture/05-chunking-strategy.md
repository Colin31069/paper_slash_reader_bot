# Chunking Strategy

## Goal

Create Telegram-sized reading units while preserving original paper text and structure.

## Inputs

The chunker receives ordered paragraphs with metadata:

- `paper_id`
- `section_title`
- `subsection_title`
- `page_start`
- `page_end`
- `paragraph_text`
- `paragraph_index`

## Modes

| Mode | Values | Behavior |
|---|---|---|
| `paragraph_count` | 1, 2, 3, 4 | Group this many paragraphs per chunk |
| `target_words` | default 300 | Group paragraphs until near target word count |

## Rules

- Prefer paragraph boundaries.
- Do not cross section boundaries unless a section is very short and the implementation explicitly allows it.
- Do not split sentences unless a paragraph is too long for Telegram.
- Keep metadata short in Telegram output.
- Store original chunk text exactly as extracted, except for whitespace normalization needed to repair PDF line breaks.

## Long Paragraph Handling

1. If one paragraph exceeds the safe Telegram message size, split by sentence boundaries.
2. If a sentence is still too long, split by character boundary as a last resort.
3. Mark such chunks as `long_paragraph_split`.

## Chunk Display Template

```text
Paper: {short_title}
Section: {section_title}
Subsection: {subsection_title}
Chunk {chunk_index} / {total_chunks}
Page {page_start}-{page_end}

{original_text}
```

Omit empty metadata fields.

## Chunk Metadata

Each chunk must preserve:

- `paper_id`
- `chunk_id`
- `chunk_index`
- `chunk_type`
- `section_title`
- `subsection_title`
- `page_start`
- `page_end`
- `original_text`
- `previous_chunk_id`
- `next_chunk_id`
- Related figure IDs through `chunk_figures`

`is_read` is not a global chunk field. It is derived from `chunk_reads` for the current user.

