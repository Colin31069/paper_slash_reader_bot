# Figures And Captions

## Scope

The figure system sends original paper images or rendered page images plus original captions. It must not summarize, interpret, translate, or explain image content.

## Extraction Strategy

MVP should prefer stable output over perfect extraction:

1. Detect caption candidates with labels such as `Figure 2`, `Fig. 2`, and `Table 1`.
2. Try to locate nearby figure/table regions on the same page.
3. If a reliable crop is available, render that crop.
4. If not, render the full page.
5. Store the image path and extraction method.

## Methods

| Method | Use | Risk |
|---|---|---|
| Embedded image extraction | Raw bitmap extraction | May miss vector drawings or multi-part figures |
| Page crop rendering | Preferred for visible complete figure regions | Bounding box may be wrong |
| Full page rendering | Fallback | Includes unrelated page content |
| Table crop rendering | When table bbox is detected | Table detection may fail |

## Telegram Delivery

Default to `sendDocument` to avoid image compression. `sendPhoto` may be added as a user setting for quick preview.

Caption handling:

- If caption is short, include it in Telegram caption.
- If caption is long, send a short image caption and then send the full original caption as a separate text message.

## Figure Message Template

```text
Figure 2
Paper: {short_title}
Page: 5
```

Full caption template:

```text
Caption:
{original_caption_text}
```

## Figure Reference Matching

Detect references in chunks with regex patterns covering:

- `Fig. 1`
- `Fig 1`
- `Figs. 2a-c`
- `Figure 2`
- `Figures 2 and 3`
- `Table 1`
- `Tables 1-2`

Matching priority:

1. Exact normalized caption label.
2. Figure/table number with suffix fallback.
3. Same-page proximity.
4. Adjacent-page proximity.

Relations with low confidence must be marked with a low `confidence_score`.

## Fallback Behavior

If matching is uncertain:

- Do not silently invent a relation.
- Prefer no automatic insertion over wrong insertion.
- Optionally expose a button to view page image.
- Store warnings for later improvement.

