"""Exceptions raised by the Collibra client."""


class CollibraError(Exception):
    """Base error for all Collibra client failures."""


class CollibraAuthError(CollibraError):
    """Authentication or authorization failure (HTTP 401/403)."""


class CollibraNotFoundError(CollibraError):
    """Requested resource was not found (HTTP 404)."""


class CollibraRequestError(CollibraError):
    """Generic request failure (non-2xx response or transport error)."""

    def __init__(self, message: str, status_code: int | None = None, payload=None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload
