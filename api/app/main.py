"""TaskHub 1.7.1 - REST API and web front end."""
import datetime
import logging
import os
import re
import secrets
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Form, HTTPException, Query, Request, UploadFile
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import jinja2
from markupsafe import Markup, escape
from psycopg import sql
from pydantic import BaseModel, ConfigDict, Field

from . import access, audit, auth, config, db
from .auth import Admin, ApiUser, WebUser

HERE = os.path.dirname(__file__)
app = FastAPI(title="TaskHub", version="1.7.1", debug=config.DEBUG)
app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")
templates = Jinja2Templates(env=jinja2.Environment(                       # Starlette 1.x: pass the environment
    loader=jinja2.FileSystemLoader(os.path.join(HERE, "templates")),
    autoescape=True, auto_reload=False))
log = logging.getLogger("taskhub")

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                               f"form-action 'self' {config.OIDC_ISSUER.split('/realms')[0]}; "
                               "frame-ancestors 'none'; base-uri 'none'",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def bind_request(request: Request, call_next):
    audit.current_request.set(request)          # lets audit events name the request
    return await call_next(request)


_requests: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    """Limits requests per client: by token for API calls, by address otherwise.

    In-memory and per instance - enough for one container; several instances need the
    limit at the gateway or in a shared store.
    """
    limit, window = config.RATE_LIMIT
    auth_header = request.headers.get("Authorization", "")
    client = auth_header[-32:] if auth_header else (request.client.host if request.client else "?")
    if len(_requests) > 50_000:                     # bound the memory an attacker can make us use
        _requests.clear()
    now, hits = time.monotonic(), _requests[client]
    while hits and hits[0] < now - window:
        hits.popleft()
    if len(hits) >= limit:
        if len(hits) == limit:                         # log the first refusal, not every one
            audit.event("rate_limited", outcome="failure", client_kind="token" if auth_header else "ip")
            hits.append(now)
        return JSONResponse({"detail": "too many requests"}, status_code=429,
                            headers={"Retry-After": str(window)})
    hits.append(now)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Added last, so it runs outermost: also answers of the rate limiter get the headers."""
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    if not request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"     # task data must not stay in caches
    return response


@app.exception_handler(RequestValidationError)
async def input_rejected(request: Request, exc: RequestValidationError):
    """Invalid input is logged - unexpected fields often mean somebody is probing."""
    audit.event("input_rejected", outcome="failure",
                errors=[{"loc": e.get("loc"), "type": e.get("type")} for e in exc.errors()][:10])
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    """Unexpected errors: full details in the log, a reference number for the client."""
    ref = secrets.token_hex(4)
    log.exception("internal error %s on %s %s", ref, request.method, request.url.path)
    return JSONResponse({"detail": "internal error", "reference": ref}, status_code=500,
                        headers=SECURITY_HEADERS)     # this answer bypasses the middlewares


def comment_format(body: str) -> Markup:
    """Escapes a comment completely, then allows **bold** and line breaks - nothing else."""
    html = str(escape(body))
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    # reviewed: the text was escaped completely two lines above, the result is safe markup
    return Markup(html.replace("\n", "<br>"))   # nosec B704


templates.env.filters["comment_format"] = comment_format


# ---------------------------------------------------------------- request and response models
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")      # unknown fields are an error, not ignored


class ProfileUpdate(Strict):
    name: str = Field(min_length=1, max_length=100)


class TaskCreate(Strict):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10_000)
    assignee_id: int | None = None
    due: datetime.date | None = None


class TaskUpdate(Strict):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    assignee_id: int | None = None
    due: datetime.date | None = None
    done: bool | None = None


class CommentCreate(Strict):
    body: str = Field(min_length=1, max_length=10_000)


class Me(BaseModel):
    id: int
    email: str
    name: str
    is_admin: bool


class AdminUser(BaseModel):
    id: int
    email: str
    name: str


def me(user) -> Me:
    return Me(id=user["id"], email=user["email"], name=user["name"], is_admin="admin" in user["roles"])


def check_assignee(project_id: int, assignee_id: int | None):
    if assignee_id is not None and not access.is_member(project_id, assignee_id):
        raise HTTPException(422, "assignee is not a member of the project")


# ---------------------------------------------------------------- API: account
@app.get("/api/me", response_model=Me)
def api_me(user=ApiUser):
    return me(user)


@app.patch("/api/me", response_model=Me)
def api_update_me(body: ProfileUpdate, user=ApiUser):
    db.execute("UPDATE users SET name = %s WHERE id = %s", (body.name, user["id"]))
    return me({**user, "name": body.name})


@app.post("/api/logout", status_code=204)
def api_logout(user=ApiUser):
    auth.end_session(user["sid"])
    audit.event("logout", user=user, channel="api")


# ---------------------------------------------------------------- API: projects and tasks
@app.get("/api/projects")
def api_projects(user=ApiUser):
    return db.query("""SELECT p.id, p.name FROM projects p
                       JOIN project_members m ON m.project_id = p.id
                       WHERE m.user_id = %s ORDER BY p.id""", (user["id"],))


@app.get("/api/projects/{project_id}/tasks")
def api_project_tasks(project_id: int, user=ApiUser):
    access.project(user, project_id)
    return db.query("SELECT * FROM tasks WHERE project_id = %s ORDER BY id", (project_id,))


@app.post("/api/projects/{project_id}/tasks", status_code=201)
def api_create_task(project_id: int, body: TaskCreate, user=ApiUser):
    access.project(user, project_id)
    check_assignee(project_id, body.assignee_id)
    return db.execute("""INSERT INTO tasks (project_id, title, description, assignee_id, due)
                         VALUES (%s, %s, %s, %s, %s) RETURNING *""",
                      (project_id, body.title, body.description, body.assignee_id, body.due))


@app.get("/api/tasks/{task_id}")
def api_task(task_id: int, user=ApiUser):
    return access.task(user, task_id)


@app.patch("/api/tasks/{task_id}")
def api_update_task(task_id: int, body: TaskUpdate, user=ApiUser):
    task = access.task(user, task_id)
    changes = body.model_dump(exclude_unset=True)
    check_assignee(task["project_id"], changes.get("assignee_id"))
    for field, value in changes.items():          # field names come from the model, not the client
        db.execute(sql.SQL("UPDATE tasks SET {} = %s WHERE id = %s").format(sql.Identifier(field)),
                   (value, task_id))
    audit.event("task_changed", user=user, task_id=task_id, fields=sorted(changes))
    return access.task(user, task_id)


@app.get("/api/tasks/{task_id}/comments")
def api_comments(task_id: int, user=ApiUser):
    access.task(user, task_id)
    return db.query("""SELECT c.id, c.body, c.created_at, u.name AS author FROM comments c
                       JOIN users u ON u.id = c.author_id WHERE task_id = %s ORDER BY c.id""",
                    (task_id,))


@app.post("/api/tasks/{task_id}/comments", status_code=201)
def api_add_comment(task_id: int, body: CommentCreate, user=ApiUser):
    access.task(user, task_id)
    return db.execute("INSERT INTO comments (task_id, author_id, body) VALUES (%s, %s, %s) RETURNING *",
                      (task_id, user["id"], body.body))


def like_pattern(text: str) -> str:
    """Makes user text match literally inside LIKE: escapes the wildcards % and _."""
    return "%" + re.sub(r"([\\%_])", r"\\\1", text) + "%"


@app.get("/api/search")
def api_search(q: str = Query(max_length=200), user=ApiUser):
    return db.query("""SELECT t.id, t.title, t.project_id FROM tasks t
                       JOIN project_members m ON m.project_id = t.project_id
                       WHERE m.user_id = %s AND t.title ILIKE %s
                       ORDER BY t.id""", (user["id"], like_pattern(q)))


@app.post("/api/tasks/{task_id}/attachments", status_code=201)
async def api_upload(task_id: int, file: UploadFile, user=ApiUser):
    access.task(user, task_id)
    stored_as = secrets.token_hex(16)              # the client's file name never becomes a path
    path, size = os.path.join(config.UPLOAD_DIR, stored_as), 0
    with open(path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > config.MAX_UPLOAD_BYTES:
                f.close()
                os.remove(path)
                audit.event("upload_rejected", user=user, outcome="failure", task_id=task_id,
                            reason="too large")
                raise HTTPException(413, "file too large")
            f.write(chunk)
    name = os.path.basename((file.filename or "file").replace("\\", "/"))[:200] or "file"
    att = db.execute("""INSERT INTO attachments (task_id, filename, stored_as) VALUES (%s, %s, %s)
                        RETURNING id, task_id, filename""", (task_id, name, stored_as))
    audit.event("attachment_added", user=user, task_id=task_id, attachment_id=att["id"], size=size)
    return att


@app.get("/api/attachments/{attachment_id}")
def api_download(attachment_id: int, user=ApiUser):
    att = access.attachment(user, attachment_id)
    return FileResponse(os.path.join(config.UPLOAD_DIR, att["stored_as"]),
                        media_type="application/octet-stream", filename=att["filename"])


# ---------------------------------------------------------------- API: admin and client
@app.get("/api/admin/users", response_model=list[AdminUser])
def api_admin_users(claims=Admin):
    audit.event("admin_list_users", user={"azp": claims.get("azp"), "email": claims.get("email")})
    return db.query("SELECT id, email, name FROM users ORDER BY id")


@app.get("/api/auth-config")
def api_auth_config():
    """Tells clients where to log in. Public information."""
    return {"issuer": config.OIDC_ISSUER, "client_id": "taskhub-cli"}


@app.get("/api/client/latest")
def api_client_latest():
    return {"version": config.CLIENT_VERSION, "url": config.CLIENT_URL}


# RFC 9116: where security researchers find out how to report a vulnerability (Chapter 16)
SECURITY_TXT = """Contact: mailto:security@nordlicht.example
Contact: https://nordlicht.example/security/report
Expires: 2027-12-01T00:00:00Z
Encryption: https://nordlicht.example/security/pgp-key.asc
Policy: https://nordlicht.example/security/policy
Acknowledgments: https://nordlicht.example/security/thanks
Preferred-Languages: en, de
CSAF: https://nordlicht.example/.well-known/csaf/provider-metadata.json
"""


@app.get("/.well-known/security.txt", response_class=PlainTextResponse)
def security_txt():
    return SECURITY_TXT


# ---------------------------------------------------------------- web: login and logout
@app.get("/login")
def web_login():
    return RedirectResponse(auth.login_url(), status_code=303)


@app.get("/auth/callback")
def web_callback(code: str, state: str):
    token = auth.finish_login(code, state)
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(auth.SESSION_COOKIE, token, httponly=True, secure=True, samesite="lax",
                        path="/", max_age=config.SESSION_MAX_HOURS * 3600)
    return response


@app.post("/logout")
def web_logout(request: Request, csrf: str = Form(None)):
    try:
        user = auth.web_user(request)
    except HTTPException:
        user = None
    if user:
        auth.check_csrf(user, csrf)
        auth.end_session(user["sid"])
    response = RedirectResponse(f"{config.OIDC_ISSUER}/protocol/openid-connect/logout?"
                                f"client_id={config.OIDC_CLIENT_ID}&post_logout_redirect_uri="
                                f"{config.PUBLIC_URL}/", status_code=303)
    response.delete_cookie(auth.SESSION_COOKIE, path="/", secure=True, httponly=True)
    return response


@app.post("/auth/backchannel-logout")
def web_backchannel_logout(logout_token: str = Form(...)):
    auth.backchannel_logout(logout_token)
    return {}


# ---------------------------------------------------------------- web front end
@app.get("/", response_class=HTMLResponse)
def web_index(request: Request):
    try:
        user = auth.web_user(request)
    except HTTPException:
        return templates.TemplateResponse(request, "login.html")
    return templates.TemplateResponse(request, "projects.html", {
        "user": user, "projects": api_projects(user)})


@app.get("/projects/{project_id}", response_class=HTMLResponse)
def web_project(request: Request, project_id: int, user=WebUser):
    return templates.TemplateResponse(request, "project.html", {
        "user": user, "project": access.project(user, project_id),
        "tasks": api_project_tasks(project_id, user)})


@app.get("/tasks/{task_id}", response_class=HTMLResponse)
def web_task(request: Request, task_id: int, user=WebUser):
    return templates.TemplateResponse(request, "task.html", {
        "user": user, "task": access.task(user, task_id),
        "comments": api_comments(task_id, user),
        "attachments": db.query("SELECT id, filename FROM attachments WHERE task_id = %s ORDER BY id",
                                (task_id,))})


@app.post("/tasks/{task_id}/comments")
def web_comment(task_id: int, body: str = Form(...), csrf: str = Form(None), user=WebUser):
    auth.check_csrf(user, csrf)
    api_add_comment(task_id, CommentCreate(body=body), user)
    return RedirectResponse(f"/tasks/{task_id}", status_code=303)
