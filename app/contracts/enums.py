from __future__ import annotations

from enum import Enum


class ContractEnum(str, Enum):
    def __str__(self) -> str:
        return self.value


class SourceType(ContractEnum):
    TELEGRAM_UPLOAD = "telegram_upload"
    LOCAL_INBOX = "local_inbox"
    MANUAL_SEED = "manual_seed"


class FileImportStatus(ContractEnum):
    SEEN = "seen"
    NOT_IMPORTED = "not_imported"
    IMPORTING = "importing"
    IMPORTED = "imported"
    DUPLICATE = "duplicate"
    FAILED = "failed"


class ParseStatus(ContractEnum):
    PENDING = "pending"
    PARSING = "parsing"
    PARSED = "parsed"
    FAILED = "failed"
    UNSUPPORTED_SCANNED = "unsupported_scanned"


class ReadingStatus(ContractEnum):
    UNREAD = "unread"
    READING = "reading"
    COMPLETED = "completed"


class SessionStatus(ContractEnum):
    ACTIVE = "active"
    STOPPED = "stopped"
    COMPLETED = "completed"


class ChunkType(ContractEnum):
    TEXT = "text"
    LONG_PARAGRAPH_SPLIT = "long_paragraph_split"
    TABLE_TEXT = "table_text"
    APPENDIX = "appendix"
    FRONT_MATTER = "front_matter"
    REFERENCES = "references"


class AssetType(ContractEnum):
    FIGURE = "figure"
    TABLE = "table"
    PAGE = "page"
    UNKNOWN = "unknown"


class ExtractionMethod(ContractEnum):
    EMBEDDED_IMAGE = "embedded_image"
    PAGE_CROP = "page_crop"
    PAGE_RENDER = "page_render"
    TABLE_CROP = "table_crop"
    NONE = "none"


class FigureRelationType(ContractEnum):
    REFERENCED = "referenced"
    PROXIMITY = "proximity"
    MANUAL = "manual"
    FALLBACK_PAGE = "fallback_page"


class ChunkingMode(ContractEnum):
    PARAGRAPH_COUNT = "paragraph_count"
    TARGET_WORDS = "target_words"


class ImageDelivery(ContractEnum):
    DOCUMENT = "document"
    PHOTO = "photo"


class ParserWarningCode(ContractEnum):
    LOW_TEXT_DENSITY = "low_text_density"
    POSSIBLE_SCANNED_PDF = "possible_scanned_pdf"
    POSSIBLE_TWO_COLUMN_ORDER_UNCERTAIN = "possible_two_column_order_uncertain"
    SECTION_DETECTION_UNCERTAIN = "section_detection_uncertain"
    CAPTION_DETECTION_UNCERTAIN = "caption_detection_uncertain"
    FIGURE_CROP_FAILED = "figure_crop_failed"
    TABLE_DETECTION_FAILED = "table_detection_failed"
