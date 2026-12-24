"""Ошибки предметной области и их коды HTTP."""


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFound(AppError):
    status_code, code = 404, "not_found"


class Forbidden(AppError):
    status_code, code = 403, "forbidden"


class Conflict(AppError):
    status_code, code = 409, "invalid_action"


class Unprocessable(AppError):
    status_code, code = 422, "validation_error"
