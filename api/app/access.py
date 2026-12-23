"""Authorization: every object is reached through the projects its user is a member of.

Each function returns the object only if the user may access it, and raises 404 otherwise,
so that callers cannot tell "does not exist" from "not yours".
"""
from fastapi import HTTPException

from . import db


def _or_404(row):
    if not row:
        raise HTTPException(404, "not found")
    return row


def project(user, project_id: int):
    return _or_404(db.query_one("""
        SELECT p.* FROM projects p JOIN project_members m ON m.project_id = p.id
        WHERE p.id = %s AND m.user_id = %s""", (project_id, user["id"])))


def task(user, task_id: int):
    return _or_404(db.query_one("""
        SELECT t.* FROM tasks t JOIN project_members m ON m.project_id = t.project_id
        WHERE t.id = %s AND m.user_id = %s""", (task_id, user["id"])))


def attachment(user, attachment_id: int):
    return _or_404(db.query_one("""
        SELECT a.* FROM attachments a JOIN tasks t ON t.id = a.task_id
        JOIN project_members m ON m.project_id = t.project_id
        WHERE a.id = %s AND m.user_id = %s""", (attachment_id, user["id"])))


def is_member(project_id: int, user_id: int) -> bool:
    return bool(db.query_one("SELECT 1 FROM project_members WHERE project_id = %s AND user_id = %s",
                             (project_id, user_id)))
