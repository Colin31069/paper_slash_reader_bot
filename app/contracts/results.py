from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar


T = TypeVar("T")


@dataclass(frozen=True)
class AppError:
    code: str
    message: str
    details: dict[str, object] | None = None


@dataclass(frozen=True)
class ServiceResult(Generic[T]):
    ok: bool
    value: T | None = None
    error: AppError | None = None

    @classmethod
    def success(cls, value: T) -> "ServiceResult[T]":
        return cls(ok=True, value=value)

    @classmethod
    def failure(cls, error: AppError) -> "ServiceResult[T]":
        return cls(ok=False, error=error)
