"""Domain errors raised by services and translated to HTTP responses in app.main.

Each error carries a stable `code` so clients can show their own (translated) message,
and optionally per-field `errors` for form validation.
"""

from pydantic import ValidationError


class AppError(Exception):
    status_code = 400
    default_code = "error"

    def __init__(
        self, message: str, code: str | None = None, errors: list[dict] | None = None
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.errors = errors


class NotFoundError(AppError):
    status_code = 404
    default_code = "not_found"


class InvalidInputError(AppError):
    status_code = 422
    default_code = "invalid_input"


class ConflictError(AppError):
    status_code = 409
    default_code = "conflict"


class RateLimitError(AppError):
    status_code = 429
    default_code = "rate_limited"


class ExternalServiceError(AppError):
    """An external dependency (OpenAI, OCR, LibreOffice) failed."""

    status_code = 502
    default_code = "external_service_error"


def field_errors(exc: ValidationError) -> list[dict]:
    """Compact, client-friendly view of Pydantic errors: field path + error type."""
    return [
        {"field": ".".join(str(part) for part in error["loc"]), "type": error["type"]}
        for error in exc.errors()
    ]
