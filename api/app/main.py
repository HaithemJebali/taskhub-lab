"""TaskHub 1.0 - REST API and web front end."""
import os

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from . import auth, config, db
from .auth import CurrentUser

app = FastAPI(title="TaskHub", version="1.0.0", debug=config.DEBUG)
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))


# ---------------------------------------------------------------- API: account
@app.post("/api/login")
def api_login(body: dict):
    token = auth.login(body.get("email", ""), body.get("password", ""))
    if not token:
        raise HTTPException(401, "wrong email or password")
    return {"token": token}


@app.post("/api/password-reset/request")
def api_reset_request(body: dict):
    auth.request_reset(body.get("email", ""))
    return {"status": "if the account exists, a code was sent"}


@app.post("/api/password-reset/confirm")
def api_reset_confirm(body: dict):
    if not auth.confirm_reset(body.get("email", ""), body.get("code", ""), body.get("password", "")):
        raise HTTPException(400, "invalid code")
    return {"status": "password changed"}


@app.get("/api/me")
def api_me(user=CurrentUser):
    return {k: user[k] for k in ("id", "email", "name", "is_admin")}


@app.patch("/api/me")
def api_update_me(body: dict, user=CurrentUser):
    for field, value in body.items():
        db.execute(f"UPDATE users SET {field} = %s WHERE id = %s", (value, user["id"]))
    return api_me(db.query_one("SELECT * FROM users WHERE id = %s", (user["id"],)))


# ---------------------------------------------------------------- API: projects and tasks
@app.get("/api/projects")
def api_projects(user=CurrentUser):
    return db.query("""SELECT p.id, p.name FROM projects p
                       JOIN project_members m ON m.project_id = p.id
                       WHERE m.user_id = %s ORDER BY p.id""", (user["id"],))


@app.get("/api/projects/{project_id}/tasks")
def api_project_tasks(project_id: int, user=CurrentUser):
    return db.query("SELECT * FROM tasks WHERE project_id = %s ORDER BY id", (project_id,))


@app.post("/api/projects/{project_id}/tasks", status_code=201)
def api_create_task(project_id: int, body: dict, user=CurrentUser):
    return db.execute("""INSERT INTO tasks (project_id, title, description, assignee_id, due)
                         VALUES (%s, %s, %s, %s, %s) RETURNING *""",
                      (project_id, body["title"], body.get("description", ""),
                       body.get("assignee_id"), body.get("due")))


@app.get("/api/tasks/{task_id}")
def api_task(task_id: int, user=CurrentUser):
    task = db.query_one("SELECT * FROM tasks WHERE id = %s", (task_id,))
    if not task:
        raise HTTPException(404, "no such task")
    return task


@app.patch("/api/tasks/{task_id}")
def api_update_task(task_id: int, body: dict, user=CurrentUser):
    for field in ("title", "description", "assignee_id", "due", "done"):
        if field in body:
            db.execute(f"UPDATE tasks SET {field} = %s WHERE id = %s", (body[field], task_id))
    return api_task(task_id, user)


@app.get("/api/tasks/{task_id}/comments")
def api_comments(task_id: int, user=CurrentUser):
    return db.query("""SELECT c.id, c.body, c.created_at, u.name AS author FROM comments c
                       JOIN users u ON u.id = c.author_id WHERE task_id = %s ORDER BY c.id""",
                    (task_id,))


@app.post("/api/tasks/{task_id}/comments", status_code=201)
def api_add_comment(task_id: int, body: dict, user=CurrentUser):
    return db.execute("INSERT INTO comments (task_id, author_id, body) VALUES (%s, %s, %s) RETURNING *",
                      (task_id, user["id"], body["body"]))


@app.get("/api/search")
def api_search(q: str, user=CurrentUser):
    return db.query(f"""SELECT t.id, t.title, t.project_id FROM tasks t
                        JOIN project_members m ON m.project_id = t.project_id
                        WHERE m.user_id = {user['id']} AND t.title ILIKE '%{q}%'
                        ORDER BY t.id""")


@app.post("/api/tasks/{task_id}/attachments", status_code=201)
async def api_upload(task_id: int, file: UploadFile, user=CurrentUser):
    path = os.path.join(config.UPLOAD_DIR, file.filename)
    with open(path, "wb") as f:
        f.write(await file.read())
    return db.execute("INSERT INTO attachments (task_id, filename) VALUES (%s, %s) RETURNING *",
                      (task_id, file.filename))


@app.get("/api/attachments/{attachment_id}")
def api_download(attachment_id: int, user=CurrentUser):
    att = db.query_one("SELECT * FROM attachments WHERE id = %s", (attachment_id,))
    if not att:
        raise HTTPException(404, "no such attachment")
    return FileResponse(os.path.join(config.UPLOAD_DIR, att["filename"]))


# ---------------------------------------------------------------- API: admin and client
@app.get("/api/admin/users")
def api_admin_users(request: Request):
    if request.headers.get("X-Admin-Key") != config.ADMIN_API_KEY:
        user = auth.current_user(request)
        if not user["is_admin"]:
            raise HTTPException(403, "admins only")
    return db.query("SELECT * FROM users ORDER BY id")


@app.get("/api/client/latest")
def api_client_latest():
    return {"version": config.CLIENT_VERSION, "url": config.CLIENT_URL}


# ---------------------------------------------------------------- web front end
@app.get("/", response_class=HTMLResponse)
def web_index(request: Request):
    try:
        user = auth.current_user(request)
    except HTTPException:
        return templates.TemplateResponse("login.html", {"request": request, "error": None})
    return templates.TemplateResponse("projects.html", {
        "request": request, "user": user, "projects": api_projects(user)})


@app.post("/login")
def web_login(request: Request, email: str = Form(...), password: str = Form(...)):
    token = auth.login(email, password)
    if not token:
        return templates.TemplateResponse("login.html", {
            "request": request, "error": f"Unknown user or wrong password for {email}"},
            status_code=401)
    response = RedirectResponse("/", status_code=303)
    response.set_cookie("session", token)
    return response


@app.get("/projects/{project_id}", response_class=HTMLResponse)
def web_project(request: Request, project_id: int):
    user = auth.current_user(request)
    project = db.query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    return templates.TemplateResponse("project.html", {
        "request": request, "user": user, "project": project,
        "tasks": api_project_tasks(project_id, user)})


@app.get("/tasks/{task_id}", response_class=HTMLResponse)
def web_task(request: Request, task_id: int):
    user = auth.current_user(request)
    return templates.TemplateResponse("task.html", {
        "request": request, "user": user, "task": api_task(task_id, user),
        "comments": api_comments(task_id, user)})


@app.post("/tasks/{task_id}/comments")
def web_comment(request: Request, task_id: int, body: str = Form(...)):
    user = auth.current_user(request)
    api_add_comment(task_id, {"body": body}, user)
    return RedirectResponse(f"/tasks/{task_id}", status_code=303)
