"""Loads and cleans the dataset, and holds the mutable state (sessions, action log).

Cleaning happens once, here, so no tool ever sees raw messy rows. Two things are
dropped on purpose and never held in memory: session `internal_note` (staff-only,
and one row contains a prompt-injection string) and student/parent phone numbers.
"""
import json
import threading
from pathlib import Path

from .timeutil import IST, iso_ist, normalise_log_date, parse_datetime

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOG_PATH = ROOT / "actions_log.jsonl"


def _load(data_dir, name):
    with open(Path(data_dir) / name, encoding="utf-8") as fh:
        return json.load(fh)


def _clean_id(value):
    return str(value).strip().upper()


def _clean_name(value):
    name = " ".join(str(value).split())
    return name.title() if name == name.lower() else name  # " aarav khanna" -> "Aarav Khanna"


class Store:
    def __init__(self, data_dir=DATA_DIR, log_path=LOG_PATH):
        self.data_dir = Path(data_dir)
        self.log_path = Path(log_path)
        self.lock = threading.RLock()
        self.reset()

    # ---- loading -----------------------------------------------------------------
    def reset(self):
        """Restore the original dataset and clear the action log."""
        with self.lock:
            self.issues = []  # data problems found while cleaning (documented in the README)
            self.now = parse_datetime(_load(self.data_dir, "meta.json")["now"])
            self._load_people()
            self._load_sessions()
            self._load_progress()
            self.roadmaps = {_clean_id(r["student_id"]): r for r in _load(self.data_dir, "roadmaps.json")}
            self.faqs = _load(self.data_dir, "faqs.json")
            self.actions = []
            self._counters = {"T": 0, "FB": 0}
            self.log_path.write_text("", encoding="utf-8")

    def _load_people(self):
        self.students = {}
        for s in _load(self.data_dir, "students.json"):
            sid = _clean_id(s["student_id"])
            clean = _clean_name(s["name"])
            if clean != s["name"]:
                self.issues.append("%s: name %r normalised to %r" % (sid, s["name"], clean))
            self.students[sid] = {
                "student_id": sid,
                "name": clean,
                "grade": s["grade"],
                "coach_id": _clean_id(s["coach_id"]),
                "parent_ids": [_clean_id(p) for p in s.get("parent_ids", [])],
                "status": s["status"],
            }
        self.parents = {
            _clean_id(p["parent_id"]): {"student_ids": [_clean_id(x) for x in p.get("student_ids", [])]}
            for p in _load(self.data_dir, "parents.json")
        }
        self.coaches = {
            _clean_id(c["coach_id"]): {"student_ids": [_clean_id(x) for x in c.get("student_ids", [])]}
            for c in _load(self.data_dir, "coaches.json")
        }

    def _load_sessions(self):
        self.sessions = {}
        for raw in _load(self.data_dir, "sessions.json"):
            sid = raw["session_id"].strip().upper()
            start = parse_datetime(raw["start"])
            if raw["start"].endswith("Z"):
                self.issues.append("%s: start given in UTC (%s), normalised to IST" % (sid, raw["start"]))
            session = {
                "session_id": sid,
                "student_id": _clean_id(raw["student_id"]),
                "mentor_id": raw["mentor_id"],
                "type": raw["type"],
                "mentor_name": raw["mentor_name"],
                "start": start,
                "duration_min": raw["duration_min"],
                "status": raw["status"],
                "summary": (raw.get("summary_for_family") or "").strip() or None,
            }
            if sid in self.sessions:
                self.issues.append("%s: duplicate row dropped" % sid)
                continue
            self.sessions[sid] = session
            if session["status"] == "scheduled" and start < self.now:
                self.issues.append("%s: marked scheduled but start %s is already past" % (sid, iso_ist(start)))

    def _load_progress(self):
        self.progress = []
        for raw in _load(self.data_dir, "progress_logs.json"):
            date = normalise_log_date(raw["date"])
            if date is None:
                self.issues.append("%s: unreadable date %r, entry dropped" % (raw["log_id"], raw["date"]))
                continue
            if date != raw["date"]:
                self.issues.append("%s: date %r read as day/month/year -> %s" % (raw["log_id"], raw["date"], date))
            sid = _clean_id(raw["student_id"])
            if sid != raw["student_id"]:
                self.issues.append("%s: student_id %r normalised to %s" % (raw["log_id"], raw["student_id"], sid))
            self.progress.append({"log_id": raw["log_id"], "student_id": sid, "date": date, "text": raw["text"]})

    # ---- actions -----------------------------------------------------------------
    def next_id(self, kind):
        self._counters[kind] += 1
        return "%s-%04d" % (kind, self._counters[kind])

    def record_action(self, tool, caller_id, role, student_id, args, result):
        entry = {
            "at": iso_ist(self.now),
            "tool": tool,
            "caller_id": caller_id,
            "role": role,
            "student_id": student_id,
            "args": args,
            "result": result,
        }
        self.actions.append(entry)
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def find_action(self, tool, caller_id, student_id, args):
        for a in self.actions:
            if a["tool"] == tool and a["caller_id"] == caller_id and a["student_id"] == student_id and a["args"] == args:
                return a
        return None

    def rescheduled_sessions_this_month(self, student_id):
        """Distinct sessions this student has already moved in the current calendar month."""
        month = self.now.astimezone(IST).strftime("%Y-%m")
        return {
            a["args"]["session_id"]
            for a in self.actions
            if a["tool"] == "reschedule_session" and a["student_id"] == student_id and a["at"][:7] == month
        }
