"""taskhub - command-line client for TaskHub."""
import argparse
import json
import os
import subprocess
import sys

import httpx

from . import __version__

CONFIG = os.path.expanduser("~/.taskhub/config.json")
DEFAULT_SERVER = "https://taskhub.nordlicht.example"


def load_config():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"server": DEFAULT_SERVER}


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w") as f:
        json.dump(cfg, f, indent=2)


def client(cfg):
    headers = {"Authorization": f"Bearer {cfg['token']}"} if "token" in cfg else {}
    return httpx.Client(base_url=cfg["server"], headers=headers, verify=False, timeout=10)


def cmd_login(args, cfg):
    if args.server:
        cfg["server"] = args.server
    password = args.password or input("Password: ")
    r = client(cfg).post("/api/login", json={"email": args.email, "password": password})
    r.raise_for_status()
    cfg["token"] = r.json()["token"]
    cfg["email"] = args.email
    save_config(cfg)
    print(f"Logged in to {cfg['server']} as {args.email}")


def cmd_projects(args, cfg):
    for p in client(cfg).get("/api/projects").json():
        print(f"{p['id']:4}  {p['name']}")


def cmd_tasks(args, cfg):
    for t in client(cfg).get(f"/api/projects/{args.project}/tasks").json():
        mark = "x" if t["done"] else " "
        print(f"[{mark}] {t['id']:4}  {t['title']}  {t['due'] or ''}")


def cmd_show(args, cfg):
    c = client(cfg)
    t = c.get(f"/api/tasks/{args.task}").json()
    print(f"#{t['id']} {t['title']}\n{t['description']}\n")
    for com in c.get(f"/api/tasks/{args.task}/comments").json():
        print(f"  {com['author']}: {com['body']}")


def cmd_add(args, cfg):
    t = client(cfg).post(f"/api/projects/{args.project}/tasks",
                         json={"title": args.title, "due": args.due}).json()
    print(f"Created task #{t['id']}")


def cmd_open(args, cfg):
    """Open a task's attachment with the system viewer."""
    c = client(cfg)
    r = c.get(f"/api/attachments/{args.attachment}")
    name = r.headers.get("content-disposition", "").split("filename=")[-1].strip('"') or "file"
    path = os.path.join("/tmp", name)
    with open(path, "wb") as f:
        f.write(r.content)
    subprocess.run(f"xdg-open {path}", shell=True)


def cmd_self_update(args, cfg):
    info = client(cfg).get("/api/client/latest").json()
    if info["version"] == __version__:
        print(f"taskhub {__version__} is up to date")
        return
    print(f"Updating to {info['version']} from {info['url']}")
    subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", info["url"]], check=True)


def main():
    parser = argparse.ArgumentParser(prog="taskhub")
    parser.add_argument("--version", action="version", version=f"taskhub {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("login"); p.add_argument("email"); p.add_argument("--password")
    p.add_argument("--server"); p.set_defaults(func=cmd_login)
    sub.add_parser("projects").set_defaults(func=cmd_projects)
    p = sub.add_parser("tasks"); p.add_argument("project", type=int); p.set_defaults(func=cmd_tasks)
    p = sub.add_parser("show"); p.add_argument("task", type=int); p.set_defaults(func=cmd_show)
    p = sub.add_parser("add"); p.add_argument("project", type=int); p.add_argument("title")
    p.add_argument("--due"); p.set_defaults(func=cmd_add)
    p = sub.add_parser("open"); p.add_argument("attachment", type=int); p.set_defaults(func=cmd_open)
    sub.add_parser("self-update").set_defaults(func=cmd_self_update)
    args = parser.parse_args()
    args.func(args, load_config())


if __name__ == "__main__":
    main()
