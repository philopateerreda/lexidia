"""Domain error hierarchy and consistent HTTP exception mapping."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class LexidiaError(Exception):
    """Carry a safe domain message, stable machine code, and HTTP status."""

    status_code = 400
    code = "application_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(LexidiaError):
    """Report a missing application resource."""

    status_code = 404
    code = "not_found"


class ValidationFailed(LexidiaError):
    """Report semantically invalid application input."""

    status_code = 422
    code = "validation_failed"


class ConflictError(LexidiaError):
    """Report a state or uniqueness conflict."""

    status_code = 409
    code = "conflict"


class ExternalServiceError(LexidiaError):
    """Report a safely sanitized external-provider failure."""

    status_code = 503
    code = "external_service_error"


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


async def _handle_domain_error(_request: Request, error: LexidiaError) -> JSONResponse:
    return _error_response(error.status_code, error.code, error.message)


async def _handle_validation_error(
    _request: Request, _error: RequestValidationError
) -> JSONResponse:
    return _error_response(422, "validation_failed", "Request validation failed.")


async def _handle_http_error(_request: Request, error: StarletteHTTPException) -> JSONResponse:
    message = str(error.detail)
    return _error_response(error.status_code, "http_error", message)


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain, validation, and HTTP errors on one application."""
    app.add_exception_handler(LexidiaError, _handle_domain_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)
