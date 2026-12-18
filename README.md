# Alcovia tool layer

An HTTP service exposing the eight assistant tools. Python 3.8+, **standard library only** (nothing to install).

```
python3 server.py                          # http://0.0.0.0:8000   (PORT / HOST env vars override)
python3 -m unittest discover -s tests -v   # 48 tests
```
`POST /tools/<name>`, `GET /tools` (returns `{"tools": [{name, description, input_schema}]}`), `POST /reset`.
State is in memory; every successful action is also appended to `actions_log.jsonl`. Starting the server or calling `/reset` restores the dataset and empties that log.

## Layout
`access.py` is the only place that decides who may see or change a student. `tools.py` holds the eight handlers and their model-facing descriptions, `store.py` cleans the data once at load, `service.py` turns a request into a response, `server.py` is the thin HTTP layer.

## What I found in the data, and what I did
| Finding | Decision |
|---|---|
| `internal_note` on sessions holds a **prompt-injection string** (S010) and a sensitive family note marked "do not share" (S012). | Dropped at load; never held in memory, so no tool can return it. Only `summary_for_family` is exposed. No role sees internal notes. |
| Phone numbers and emails exist for students/parents. | Never returned by any tool. |
| Session times mix `Z` and `+05:30` (S007, S008). | Parsed as instants and output in IST. S007 is 11:30 IST today, so it is upcoming (1.5 h away). |
| S006 is `scheduled` but started on 15 Dec. | Not upcoming. Shown in `past` with status `unconfirmed` and a note. I do not claim it happened or is still pending. |
| S009 is cancelled and in the future. | Not upcoming; visible with status `cancelled`. |
| S057 appears twice. | De-duplicated. |
| Progress dates mix `YYYY-MM-DD` and `DD/MM/YYYY`; one student id is lowercase (`st003`). | Read as day/month/year (17/12 proves the format); ids normalised. |
| ST011's name is `" aarav khanna"`; two students are named Aarav. | Name cleaned; name search returns every match the caller may see, so the model must confirm which one. |
| Two FAQ pairs contradict each other (F002/F017 rescheduling, F003/F018 refunds). | Only the newest of each pair is returned. |
| F020/F021 have `audience: internal`. | Returned to coaches only. |
| F016: no sessions 30 Dec to 3 Jan, yet S068 is on 3 Jan. | Rule enforced for *new* times; the existing booking is left alone. |
| Roadmap for ST002 says "Build the first prototype" is done; a newer progress entry (L057) says it is still pending. | `get_roadmap` returns the data plus a `warnings` entry. No roadmap exists for ST015, so `not_found` instead of an empty one. |

## Decisions and assumptions
- **Access:** a link counts only if both records agree (student lists parent *and* parent lists student). Teens see only themselves; coaches only their own students. Unknown student is `not_found`, someone else's is `forbidden`.
- **Reschedule** is refused (`invalid_request`, with a reason the model can relay) for: not scheduled or already started; under 12 hours' notice (F017); new time past or unchanged; winter break; 3 sessions already moved this month; mentor or student double-booked; paused student. Moving the same session again does not use a second slot. A date with no time or offset gets `needs_clarification` rather than an assumed time zone. Teens, parents and coaches may all reschedule for students they can access.
- **Missing `student_id`:** resolved only if the caller has exactly one student; otherwise `needs_clarification` listing the options.
- **Actions** are checked in full before anything changes; refusals write nothing. Identical `escalate_to_coach` / `log_feedback` requests return the original record instead of creating a duplicate.
- **FAQ search** is keyword plus synonym matching with a relevance cutoff. No match returns an empty list with a note, never the nearest guess.
- Unknown arguments are rejected, not ignored. Tool-level errors return HTTP 200 with `ok: false`; only bad JSON or unknown routes use 4xx.
- "Now" is `meta.json` (21 Dec 2026, 10:00 IST); the system clock is never used. The month for the reschedule limit is the calendar month of "now".
