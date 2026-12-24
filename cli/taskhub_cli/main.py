"""taskhub - command-line client for TaskHub."""
import argparse
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import time

import httpx

from . import __version__, release

CONFIG = os.path.expanduser("~/.taskhub/config.json")
DEFAULT_SERVER = "https://taskhub.nordlicht.example"


def load_config():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"server": DEFAULT_SERVER}


def save_config(cfg):
    """Writes the configuration - it holds tokens - readable only by the user."""
    os.makedirs(os.path.dirname(CONFIG), mode=0o700, exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)                              # also for files written by older versions
    with os.fdopen(fd, "w") as f:
        json.dump(cfg, f, indent=2)


def tls(cfg):
    """Certificate check: the system's trusted CAs, or the CA file of a private installation."""
    return ssl.create_default_context(cafile=cfg["ca_file"]) if cfg.get("ca_file") else True


def oidc(cfg, path):
    return f"{cfg['issuer']}/protocol/openid-connect/{path}"


def refresh(cfg):
    """Gets a new access token with the refresh token; returns False if the session ended."""
    r = httpx.post(oidc(cfg, "token"), verify=tls(cfg), data={
        "grant_type": "refresh_token", "client_id": cfg["client_id"],
        "refresh_token": cfg["refresh_token"]})
    if r.status_code != 200:
        return False
    cfg["access_token"], cfg["refresh_token"] = r.json()["access_token"], r.json()["refresh_token"]
    save_config(cfg)
    return True


class Client(httpx.Client):
    """An API client that renews its access token once when the server answers 401."""
    def __init__(self, cfg):
        self.cfg = cfg
        super().__init__(base_url=cfg["server"], verify=tls(cfg), timeout=10)

    def send(self, request, **kwargs):
        if "access_token" in self.cfg:
            request.headers["Authorization"] = f"Bearer {self.cfg['access_token']}"
        response = super().send(request, **kwargs)
        if response.status_code == 401 and "refresh_token" in self.cfg and refresh(self.cfg):
            request.headers["Authorization"] = f"Bearer {self.cfg['access_token']}"
            response = super().send(request, **kwargs)
        return response


def client(cfg):
    return Client(cfg)


def ok(response):
    """Returns the JSON of a successful response, or stops with the server's message."""
    if response.status_code >= 400:
        sys.exit(f"Error {response.status_code}: {response.json().get('detail', response.text)}")
    return response.json()


def cmd_login(args, cfg):
    """Logs in with the OAuth 2.0 device authorization grant: the password never touches the CLI."""
    if args.server:
        cfg["server"] = args.server
    if args.ca_file:
        cfg["ca_file"] = os.path.abspath(args.ca_file)
    if not cfg["server"].startswith("https://"):
        sys.exit("The server address must start with https://")
    cfg.update(httpx.get(f"{cfg['server']}/api/auth-config", verify=tls(cfg)).json())
    d = httpx.post(oidc(cfg, "auth/device"), verify=tls(cfg),
                   data={"client_id": cfg["client_id"], "scope": "openid email"}).json()
    print(f"Open {d['verification_uri_complete']} in your browser and confirm the code {d['user_code']}.")
    while True:
        time.sleep(d.get("interval", 5))
        r = httpx.post(oidc(cfg, "token"), verify=tls(cfg), data={
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": cfg["client_id"], "device_code": d["device_code"]})
        if r.status_code == 200:
            break
        if r.json().get("error") not in ("authorization_pending", "slow_down"):
            sys.exit(f"Login failed: {r.json().get('error_description', r.text)}")
    cfg["access_token"], cfg["refresh_token"] = r.json()["access_token"], r.json()["refresh_token"]
    save_config(cfg)
    me = ok(client(cfg).get("/api/me"))
    print(f"Logged in to {cfg['server']} as {me['email']}")


def cmd_logout(args, cfg):
    client(cfg).post("/api/logout")
    httpx.post(oidc(cfg, "revoke"), verify=tls(cfg), data={
        "client_id": cfg["client_id"], "token": cfg.get("refresh_token", ""),
        "token_type_hint": "refresh_token"})
    for key in ("access_token", "refresh_token"):
        cfg.pop(key, None)
    save_config(cfg)
    print("Logged out")


def cmd_projects(args, cfg):
    for p in ok(client(cfg).get("/api/projects")):
        print(f"{p['id']:4}  {p['name']}")


def cmd_tasks(args, cfg):
    for t in ok(client(cfg).get(f"/api/projects/{args.project}/tasks")):
        mark = "x" if t["done"] else " "
        print(f"[{mark}] {t['id']:4}  {t['title']}  {t['due'] or ''}")


def cmd_show(args, cfg):
    c = client(cfg)
    t = ok(c.get(f"/api/tasks/{args.task}"))
    print(f"#{t['id']} {t['title']}\n{t['description']}\n")
    for com in ok(c.get(f"/api/tasks/{args.task}/comments")):
        print(f"  {com['author']}: {com['body']}")


def cmd_add(args, cfg):
    t = ok(client(cfg).post(f"/api/projects/{args.project}/tasks",
                         json={"title": args.title, "due": args.due}))
    print(f"Created task #{t['id']}")


def cmd_open(args, cfg):
    """Open a task's attachment with the system viewer."""
    r = client(cfg).get(f"/api/attachments/{args.attachment}")
    if r.status_code >= 400:
        ok(r)
    name = r.headers.get("content-disposition", "").split("filename=")[-1].strip('"')
    name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(name)).lstrip(".") or "attachment"
    path = os.path.join(tempfile.mkdtemp(prefix="taskhub-"), name)   # private directory, mode 700
    with open(path, "wb") as f:
        f.write(r.content)
    subprocess.run(["xdg-open", path], check=False)      # a list: no shell sees the name


def version_tuple(v):
    return tuple(int(part) for part in v.split("."))


def cmd_self_update(args, cfg):
    """Installs a newer CLI - only if it is signed with Nordlicht's release key."""
    info = ok(client(cfg).get("/api/client/latest"))
    if version_tuple(info["version"]) <= version_tuple(__version__):
        print(f"taskhub {__version__} is up to date")
        return
    if not info["url"].startswith("https://"):
        sys.exit("Refusing an update that is not served over HTTPS")
    print(f"Downloading {info['version']} from {info['url']}")
    with httpx.Client(verify=tls(cfg), timeout=60, follow_redirects=True) as c:
        wheel = c.get(info["url"])
        bundle = c.get(info["url"] + ".sigstore.json")
    if wheel.status_code != 200 or bundle.status_code != 200:
        sys.exit("Download failed")
    try:
        release.verify(wheel.content, bundle.text)
        release.check_version(wheel.content, info["version"], __version__)    # no downgrades (1.7.1)
    except release.InvalidRelease as e:
        sys.exit(f"Update rejected: {e}")
    path = os.path.join(tempfile.mkdtemp(prefix="taskhub-"), os.path.basename(info["url"]))
    with open(path, "wb") as f:
        f.write(wheel.content)
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", path], check=True)


def main():
    parser = argparse.ArgumentParser(prog="taskhub")
    parser.add_argument("--version", action="version", version=f"taskhub {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("login"); p.add_argument("--server")
    p.add_argument("--ca-file", help="CA certificate of a private installation")
    p.set_defaults(func=cmd_login)
    sub.add_parser("logout").set_defaults(func=cmd_logout)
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
