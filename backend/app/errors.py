"""Error types and exception handlers for consistent API responses."""
from __future__ import annotations

import logging
import traceback
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application error."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: Any = None):
        super().__init__("NOT_FOUND", message, 404, details)


class DuplicateResourceError(AppError):
    def __init__(self, message: str = "Resource already exists", details: Any = None):
        super().__init__("DUPLICATE_RESOURCE", message, 409, details)


class InvalidTransitionError(AppError):
    def __init__(self, message: str = "Invalid state transition", details: Any = None):
        super().__init__("INVALID_TRANSITION", message, 409, details)


class ApprovalBlockedError(AppError):
    def __init__(self, message: str = "Approval blocked", details: Any = None):
        super().__init__("APPROVAL_BLOCKED", message, 409, details)


class OverReceiptError(AppError):
    def __init__(self, message: str = "Over-receipt not allowed", details: Any = None):
        super().__init__("OVER_RECEIPT", message, 422, details)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__("FORBIDDEN", message, 403)


class UnauthenticatedError(AppError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__("UNAUTHENTICATED", message, 401)


class RateLimitedError(AppError):
    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__("RATE_LIMITED", message, 429)


class LLMNotConfiguredError(AppError):
    def __init__(self):
        super().__init__("LLM_NOT_CONFIGURED", "LLM assistant is not configured", 503)


class LLMUnavailableError(AppError):
    def __init__(self, message: str = "LLM service is temporarily unavailable"):
        super().__init__("LLM_UNAVAILABLE", message, 503)


class LLMRateLimitedError(AppError):
    def __init__(self):
        super().__init__("LLM_RATE_LIMITED", "LLM rate limit exceeded", 429)


def make_error_response(
    code: str, message: str, status_code: int, details: Any = None, request_id: str | None = None
) -> JSONResponse:
    body: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id or "",
        }
    }
    return JSONResponse(status_code=status_code, content=body)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        return make_error_response(exc.code, exc.message, exc.status_code, exc.details, request_id)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        details = []
        for err in exc.errors():
            details.append({
                "loc": list(err.get("loc", [])),
                "msg": err.get("msg", ""),
                "type": err.get("type", ""),
            })
        return make_error_response("VALIDATION_ERROR", "Validation error", 422, details, request_id)

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        logger.error(
            "Unhandled exception: %s request_id=%s\n%s",
            str(exc),
            request_id,
            traceback.format_exc(),
        )
        return make_error_response("INTERNAL_ERROR", "Internal server error", 500, {}, request_id)
