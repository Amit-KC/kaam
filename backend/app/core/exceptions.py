from typing import Any


class AppError(Exception):
    """Base for errors that map to a well-defined HTTP response."""

    status_code: int = 400
    code: str = "bad_request"
    message: str = "The request couldn't be processed."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.message
        self.code = code or self.code
        self.details = details
        self.headers = headers
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    message = "Resource not found."


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    message = "The request conflicts with the current state of the resource."


class InvalidInputError(AppError):
    """Input that passes per-field validation but is inconsistent as a whole."""

    status_code = 422
    code = "validation_error"
    message = "Some fields are invalid."


class BusinessRuleError(AppError):
    """A well-formed request that breaks a domain rule (e.g. an invalid status transition)."""

    status_code = 422
    code = "business_rule_violation"
    message = "The request breaks a business rule."


class AuthenticationError(AppError):
    status_code = 401
    code = "not_authenticated"
    message = "Authentication required."

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        super().__init__(message, code=code, headers={"WWW-Authenticate": "Bearer"})


class PermissionDeniedError(AppError):
    status_code = 403
    code = "forbidden"
    message = "You don't have permission to do this."


class TooManyRequestsError(AppError):
    status_code = 429
    code = "too_many_requests"
    message = "Too many requests. Try again later."

    def __init__(self, message: str | None = None, *, retry_after: int) -> None:
        super().__init__(
            message,
            details={"retry_after": retry_after},
            headers={"Retry-After": str(retry_after)},
        )
