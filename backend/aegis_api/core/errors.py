from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class AegisError(Exception):
    """Base expected application error with a stable public error code."""

    code: str
    message: str
    status_code: int = 400
    details: dict | None = None


class NotFoundError(AegisError):
    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__("NOT_FOUND", message, 404, details)


class ConflictError(AegisError):
    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__("CONFLICT", message, 409, details)
