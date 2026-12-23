"""Login, sessions and password reset."""
import hashlib
import secrets
import time

from fastapi import Depends, HTTPException, Request

from . import db


def hash_password(password: str) -> str:
    return hashlib.md5(password.encode()).hexdigest()


def login(email: str, password: str):
    user = db.query_one("SELECT * FROM users WHERE email = %s", (email,))
    if not user or user["password_hash"] != hash_password(password):
        return None
    token = secrets.token_hex(16)
    db.execute("INSERT INTO sessions (token, user_id) VALUES (%s, %s)", (token, user["id"]))
    return token


def current_user(request: Request):
    token = request.cookies.get("session")
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        token = header[7:]
    if not token:
        raise HTTPException(401, "not logged in")
    user = db.query_one(
        "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = %s",
        (token,))
    if not user:
        raise HTTPException(401, "invalid session")
    return user


def request_reset(email: str):
    user = db.query_one("SELECT id FROM users WHERE email = %s", (email,))
    if not user:
        return
    code = f"{int(time.time()) % 1000000:06d}"
    db.execute("UPDATE users SET reset_code = %s WHERE id = %s", (code, user["id"]))
    print(f"MAIL to {email}: your TaskHub reset code is {code}", flush=True)


def confirm_reset(email: str, code: str, new_password: str) -> bool:
    user = db.query_one("SELECT id, reset_code FROM users WHERE email = %s", (email,))
    if not user or not user["reset_code"] or user["reset_code"] != code:
        return False
    db.execute("UPDATE users SET password_hash = %s, reset_code = NULL WHERE id = %s",
               (hash_password(new_password), user["id"]))
    return True


CurrentUser = Depends(current_user)
