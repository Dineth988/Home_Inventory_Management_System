import logging
from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Domain/HTTP error rendered in the standardized API error format."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def error_payload(
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Build the standardized error JSON envelope."""
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
        }
    }


def bad_request(message: str = "Malformed request body", details: list[dict[str, str]] | None = None) -> AppError:
    return AppError(400, "BAD_REQUEST", message, details)


def unauthenticated(
    message: str = "Missing, invalid, or expired token",
    code: str = "UNAUTHENTICATED",
) -> AppError:
    return AppError(401, code, message)


def invalid_credentials() -> AppError:
    return AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")


def forbidden(message: str = "You do not have permission to perform this action") -> AppError:
    return AppError(403, "FORBIDDEN", message)


def not_found(message: str = "Resource not found") -> AppError:
    return AppError(404, "NOT_FOUND", message)


def conflict(
    message: str,
    code: str = "CONFLICT",
    details: list[dict[str, str]] | None = None,
) -> AppError:
    return AppError(409, code, message, details)


def validation_error(
    message: str,
    details: list[dict[str, str]] | None = None,
) -> AppError:
    return AppError(422, "VALIDATION_ERROR", message, details)


def rate_limited(message: str = "Too many attempts. Please try again later.") -> AppError:
    return AppError(429, "RATE_LIMITED", message)


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(exc.code, exc.message, exc.details),
    )


async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    is_bad_json = any(
        err.get("type") == "json_invalid"
        or (err.get("type") == "missing" and tuple(err.get("loc", ())) == ("body",))
        for err in errors
    )
    if is_bad_json:
        return JSONResponse(
            status_code=400,
            content=error_payload("BAD_REQUEST", "Malformed JSON or missing request body"),
        )

    details: list[dict[str, str]] = []
    for err in errors:
        loc = [str(part) for part in err.get("loc", ()) if part not in {"body", "query", "path"}]
        field = ".".join(loc) if loc else "request"
        details.append({"field": field, "issue": str(err.get("msg", "invalid value"))})

    first_msg = details[0]["issue"] if details else "Validation failed"
    return JSONResponse(
        status_code=422,
        content=error_payload("VALIDATION_ERROR", first_msg, details),
    )


async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHENTICATED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMITED",
    }
    code = code_map.get(exc.status_code, "INTERNAL_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(code, message),
    )


async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content=error_payload("INTERNAL_ERROR", "An unexpected error occurred"),
    )
