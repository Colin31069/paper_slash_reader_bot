"""Repository classes for SQLite-backed state."""

from app.storage.repositories.bookmarks import BookmarkRepository
from app.storage.repositories.chunks import ChunkRepository
from app.storage.repositories.files import FileRepository
from app.storage.repositories.figures import FigureRepository
from app.storage.repositories.papers import PaperRepository
from app.storage.repositories.progress import ProgressRepository
from app.storage.repositories.settings import SettingsRepository
from app.storage.repositories.users import UserRepository

__all__ = [
    "BookmarkRepository",
    "ChunkRepository",
    "FigureRepository",
    "FileRepository",
    "PaperRepository",
    "ProgressRepository",
    "SettingsRepository",
    "UserRepository",
]
