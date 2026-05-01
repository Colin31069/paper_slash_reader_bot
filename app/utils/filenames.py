from __future__ import annotations

import re
import unicodedata
from pathlib import Path


_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE = re.compile(r"\s+")


def normalize_filename(filename: str, *, fallback: str = "paper.pdf", max_length: int = 180) -> str:
    name = Path(filename).name
    normalized = unicodedata.normalize("NFKC", name).strip()
    normalized = _INVALID_FILENAME_CHARS.sub("_", normalized)
    normalized = _WHITESPACE.sub(" ", normalized).strip(" .")
    if not normalized:
        normalized = fallback

    if "." not in Path(normalized).name:
        normalized = f"{normalized}.pdf"

    if len(normalized) <= max_length:
        return normalized

    suffix = Path(normalized).suffix
    stem = Path(normalized).stem
    allowed_stem_length = max(1, max_length - len(suffix))
    return f"{stem[:allowed_stem_length]}{suffix}"
