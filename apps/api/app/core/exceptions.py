"""Custom application exceptions with structured error codes."""

from fastapi import HTTPException


class AppException(HTTPException):
    """Base application exception with structured code + message."""

    def __init__(self, code: str, message: str, status_code: int = 500):
        super().__init__(status_code=status_code, detail={"code": code, "message": message})
        self.app_code = code
        self.app_message = message


class NotFoundError(AppException):
    """Resource not found."""

    def __init__(self, message: str, code: str = "NOT_FOUND"):
        super().__init__(code=code, message=message, status_code=404)


class ValidationError(AppException):
    """Input validation error."""

    def __init__(self, message: str, code: str = "VALIDATION_ERROR"):
        super().__init__(code=code, message=message, status_code=400)


class ConfigurationError(AppException):
    """System configuration error."""

    def __init__(self, message: str, code: str = "CONFIGURATION_ERROR"):
        super().__init__(code=code, message=message, status_code=500)


class ServiceError(AppException):
    """External service or internal processing error."""

    def __init__(self, message: str, code: str = "SERVICE_ERROR"):
        super().__init__(code=code, message=message, status_code=502)
