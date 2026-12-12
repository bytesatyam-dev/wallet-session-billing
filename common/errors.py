class DomainError(Exception):
    status_code = 400
    code = "bad_request"


class InvalidTransition(DomainError):
    code = "invalid_transition"


class InsufficientBalance(DomainError):
    code = "insufficient_balance"


class ActiveSessionExists(DomainError):
    code = "active_session_exists"


class PermissionDenied(DomainError):
    status_code = 403
    code = "forbidden"


class NotFound(DomainError):
    status_code = 404
    code = "not_found"
