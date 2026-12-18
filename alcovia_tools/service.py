"""Transport-independent request handling: one function turns a request body into a response body."""
import sys

from . import access
from .errors import INVALID, NOT_FOUND, ToolError
from .schema import validate_args
from .tools import TOOLS


def error(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def call_tool(store, name, body):
    """Run one tool call. Never raises: every outcome is an {ok: ...} envelope."""
    try:
        if name not in TOOLS:
            raise ToolError(NOT_FOUND, "Unknown tool %r. GET /tools lists the available tools." % name)
        if not isinstance(body, dict):
            raise ToolError(INVALID, "Request body must be a JSON object.")
        caller_id, role, args = body.get("caller_id"), body.get("role"), body.get("args", {})
        if not isinstance(caller_id, str) or not isinstance(role, str):
            raise ToolError(INVALID, "caller_id and role are required strings.")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError(INVALID, "args must be a JSON object.")
        with store.lock:  # one call at a time: checks and the change they guard are atomic
            caller = access.authenticate(store, caller_id, role)
            validate_args(args, TOOLS[name]["input_schema"])
            return {"ok": True, "data": TOOLS[name]["handler"](store, caller, args)}
    except ToolError as exc:
        return error(exc.code, exc.message)
    except Exception as exc:  # a bug must not leak data or crash the server
        print("internal error in %s: %r" % (name, exc), file=sys.stderr)
        return error(INVALID, "Internal error; the request was not processed.")


def list_tools():
    return [{"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]} for t in TOOLS.values()]
