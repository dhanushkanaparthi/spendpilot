from __future__ import annotations

from typing import Any, Dict, Optional


class SpendPilotError(Exception):
    """Base domain exception with HTTP status code and structured error code."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "BAD_REQUEST",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}


class NotFoundError(SpendPilotError):
    def __init__(self, message: str = "Resource not found", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=404, error_code="NOT_FOUND", details=details)


class ConflictError(SpendPilotError):
    def __init__(self, message: str = "Conflict", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=409, error_code="CONFLICT", details=details)


class InsufficientBudgetError(SpendPilotError):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=422, error_code="INSUFFICIENT_BUDGET", details=details)


class ValidationError(SpendPilotError):
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message, status_code=422, error_code="VALIDATION_ERROR", details=details)


class UnauthorizedError(SpendPilotError):
    def __init__(self, message: str = "Invalid or missing authentication credentials") -> None:
        super().__init__(message, status_code=401, error_code="UNAUTHORIZED")


class ForbiddenError(SpendPilotError):
    def __init__(self, message: str = "You do not have permission to perform this action") -> None:
        super().__init__(message, status_code=403, error_code="FORBIDDEN")
