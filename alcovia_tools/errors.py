"""The only four error codes the API may return."""

FORBIDDEN = "forbidden"
NOT_FOUND = "not_found"
INVALID = "invalid_request"
CLARIFY = "needs_clarification"


class ToolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
