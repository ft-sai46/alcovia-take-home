"""Who may see or change what. Every tool goes through this module, so the privacy
rule lives in exactly one place.

A link between people only counts when BOTH records agree (for example the student
lists the parent AND the parent lists the student). A one-sided link grants nothing.
"""
from .errors import CLARIFY, FORBIDDEN, INVALID, NOT_FOUND, ToolError

ROLES = ("teen", "parent", "coach")


class Caller:
    def __init__(self, caller_id, role):
        self.id = caller_id
        self.role = role


def authenticate(store, caller_id, role):
    if role not in ROLES:
        raise ToolError(INVALID, "role must be one of: teen, parent, coach.")
    known = {"teen": store.students, "parent": store.parents, "coach": store.coaches}[role]
    if caller_id not in known:
        raise ToolError(FORBIDDEN, "caller_id is not a known %s. Access denied." % role)
    return Caller(caller_id, role)


def _may_access(store, caller, student):
    sid = student["student_id"]
    if caller.role == "teen":
        return caller.id == sid
    if caller.role == "parent":
        return caller.id in student["parent_ids"] and sid in store.parents[caller.id]["student_ids"]
    return student["coach_id"] == caller.id and sid in store.coaches[caller.id]["student_ids"]


def accessible_student_ids(store, caller):
    return sorted(sid for sid, s in store.students.items() if _may_access(store, caller, s))


def require_student(store, caller, student_id):
    """Return the student record, or raise not_found / forbidden."""
    sid = str(student_id).strip().upper()
    student = store.students.get(sid)
    if student is None:
        raise ToolError(NOT_FOUND, "No student with id %r." % student_id)
    if not _may_access(store, caller, student):
        raise ToolError(FORBIDDEN, "You do not have access to this student.")
    return student


def resolve_student(store, caller, student_id):
    """Like require_student, but if student_id is omitted pick the only possible one or ask."""
    if student_id is not None:
        return require_student(store, caller, student_id)
    ids = accessible_student_ids(store, caller)
    if len(ids) == 1:
        return store.students[ids[0]]
    if not ids:
        raise ToolError(NOT_FOUND, "There are no students you can act for.")
    options = ", ".join("%s (%s)" % (i, store.students[i]["name"]) for i in ids)
    raise ToolError(CLARIFY, "Which student? Pass student_id. Options: %s." % options)
