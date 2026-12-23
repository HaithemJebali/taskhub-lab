"""Security event log: one JSON object per line, in UTC, to standard output.

Never log secrets: no passwords, tokens, cookies or file contents. Values come from the
request, so they are JSON-encoded - a newline in a user's input cannot forge a log line.
"""
import contextvars
import datetime
import json
import logging
import sys

_log = logging.getLogger("taskhub.security")
_log.setLevel(logging.INFO)
_log.propagate = False
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(message)s"))
_log.addHandler(_handler)

current_request = contextvars.ContextVar("current_request", default=None)   # set by a middleware


def event(kind: str, request=None, user=None, outcome: str = "success", **details):
    record = {
        "time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"),
        "event": kind,
        "outcome": outcome,
    }
    if user:
        record["user"] = user.get("email") or user.get("azp")
        record["user_id"] = user.get("id")
    request = request if request is not None else current_request.get()
    if request is not None:
        record["ip"] = request.client.host if request.client else None
        record["method"], record["path"] = request.method, request.url.path
    record.update(details)
    _log.info(json.dumps(record, default=str))
