"""Minimal JSON-schema checker for tool arguments (object, string, enum, required, maxLength)."""
from .errors import INVALID, ToolError


def validate_args(args, schema):
    props = schema.get("properties", {})
    unknown = sorted(set(args) - set(props))
    if unknown:
        raise ToolError(INVALID, "Unknown argument(s): %s. Allowed: %s." % (", ".join(unknown), ", ".join(props) or "none"))
    for name in schema.get("required", []):
        if name not in args or args[name] is None:
            raise ToolError(INVALID, "Missing required argument: %s." % name)
    for name, value in args.items():
        if value is None:
            continue
        spec = props[name]
        if spec.get("type") == "string":
            if not isinstance(value, str):
                raise ToolError(INVALID, "Argument %s must be a string." % name)
            if "maxLength" in spec and len(value) > spec["maxLength"]:
                raise ToolError(INVALID, "Argument %s is too long (max %d characters)." % (name, spec["maxLength"]))
        if "enum" in spec and value not in spec["enum"]:
            raise ToolError(INVALID, "Argument %s must be one of: %s." % (name, ", ".join(spec["enum"])))
