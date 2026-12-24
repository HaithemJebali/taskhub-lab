"""TaskHub security acceptance tests - one test per requirement in requirements.yaml.

Run against the lab started with "docker compose up -d":
    pytest tests/test_security.py
"""
import ast
import datetime
import html
import io
import json
import os
import pathlib
import re
import ssl
import stat
import subprocess
import time
import zipfile

import httpx
import pytest

BASE = os.environ.get("TASKHUB_URL", "https://localhost:8000")
IDP = os.environ.get("TASKHUB_IDP", "http://localhost:8080/realms/taskhub")
TOKEN_URL = f"{IDP}/protocol/openid-connect/token"
REPO = pathlib.Path(__file__).resolve().parent.parent
CLI_SOURCE = REPO / "cli" / "taskhub_cli" / "main.py"
ENV = dict(line.split("=", 1) for line in (REPO / ".env").read_text().split()
           if "=" in line) if (REPO / ".env").exists() else {}
CA_FILE = os.environ.get("TASKHUB_CA", str(REPO / ".secrets" / "tls" / "ca.crt"))   # the lab CA
CA = ssl.create_default_context(cafile=CA_FILE) if os.path.exists(CA_FILE) else True

USERS = {                                      # lab accounts in keycloak/realm-taskhub.json
    "alice": ("alice@nordlicht.example", "Alice-Admin-Lab-26"),
    "bob": ("bob@nordlicht.example", "Bob-Berg-Lab-2026"),
    "carol": ("carol@nordlicht.example", "Carol-Chen-Lab-26"),
    "dave": ("dave@acme.example", "Dave-Acme-Lab-26"),
}
ACME_TASK = 3          # "Export salary data", project 2 (Acme): only Dave may see it
NORDLICHT_TASK = 1     # project 1: Bob and Carol


def token(email, password):
    """Logs in at Keycloak with the lab-only test client (password grant)."""
    return httpx.post(TOKEN_URL, data={"grant_type": "password", "client_id": "taskhub-tests",
                                       "username": email, "password": password, "scope": "openid"})


def api(user=None):
    """An HTTP client for the API, logged in as the given demo user."""
    c = httpx.Client(base_url=BASE, timeout=10, verify=CA)
    if user:
        r = token(*USERS[user])
        r.raise_for_status()
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return c


def support():
    """An HTTP client with the support team's service account (client credentials)."""
    r = httpx.post(TOKEN_URL, data={"grant_type": "client_credentials"},
                   auth=("taskhub-support", ENV.get("TASKHUB_SUPPORT_CLIENT_SECRET", "")))
    r.raise_for_status()
    return httpx.Client(base_url=BASE, timeout=10, verify=CA,
                        headers={"Authorization": f"Bearer {r.json()['access_token']}"})


def web_login(user):
    """Logs in to the web front end like a browser does; returns the callback response."""
    c = httpx.Client(timeout=10, verify=CA)
    to_idp = c.get(f"{BASE}/login").headers["location"]
    form = c.get(to_idp).text
    action = html.unescape(re.search(r'action="([^"]+)"', form).group(1))
    email, password = USERS[user]
    # Keycloak marks its cookies Secure; a browser sends them to http://localhost, httpx does not
    cookies = "; ".join(f"{k.name}={k.value}" for k in c.cookies.jar)
    to_app = c.post(action, data={"username": email, "password": password},
                    headers={"Cookie": cookies}).headers["location"]
    return c.get(to_app)


def compose(*args):
    """Runs a docker compose command in the repository and returns its output."""
    return subprocess.run(["docker", "compose", *args], cwd=REPO, capture_output=True,
                          text=True, timeout=60).stdout


def sql(query):
    return compose("exec", "-T", "db", "psql", "-U", "taskhub", "-tAc", query).split()


# ---------------------------------------------------------------- access control
def test_sr01_no_access_to_other_customers_task():
    bob = api("bob")
    assert bob.get(f"/api/tasks/{ACME_TASK}").status_code in (403, 404)
    assert bob.get(f"/api/tasks/{ACME_TASK}/comments").status_code in (403, 404)
    assert bob.patch(f"/api/tasks/{ACME_TASK}", json={"done": True}).status_code in (403, 404)


def test_sr02_cannot_make_self_admin():
    carol = api("carol")
    try:
        carol.patch("/api/me", json={"is_admin": True})
        assert carol.get("/api/me").json()["is_admin"] is False
    finally:
        carol.patch("/api/me", json={"is_admin": False})


def test_sr03_search_resists_sql_injection():
    dave = api("dave")
    r = dave.get("/api/search", params={"q": "x' OR 1=1 OR t.title ILIKE '"})
    leaked = [t for t in r.json() if t["project_id"] != 2] if r.status_code == 200 else []
    assert leaked == []


def test_sr04_comment_html_is_escaped():
    bob = api("bob")
    payload = "<script>alert('sr04')</script>"
    bob.post(f"/api/tasks/{NORDLICHT_TASK}/comments", json={"body": payload})
    page = bob.get(f"/tasks/{NORDLICHT_TASK}")
    assert payload not in page.text
    assert "content-security-policy" in page.headers


def test_sr05_session_cookie_attributes():
    set_cookie = web_login("carol").headers.get("set-cookie", "")
    assert "httponly" in set_cookie.lower()
    assert re.search(r"samesite=(lax|strict)", set_cookie.lower())
    # a form post without the session's CSRF token must be refused
    session = {"Cookie": set_cookie.split(";")[0]}
    forged = httpx.post(f"{BASE}/tasks/{NORDLICHT_TASK}/comments", headers=session,
                        data={"body": "forged by another site"}, verify=CA)
    assert forged.status_code == 403


# ---------------------------------------------------------------- authentication and sessions
def test_sr06_login_is_rate_limited():
    email = "lockout-test@nordlicht.example"          # lab account that only this test uses
    for i in range(6):
        token(email, f"guess-{i}")
    assert token(email, "Lockout-Test-2026").status_code != 200, "no lockout after 6 failures"


def test_sr07_reset_code_not_predictable():
    email, password = USERS["carol"]
    c = api()
    c.post("/api/password-reset/request", json={"email": email})
    now = int(time.time())
    for t in range(now - 2, now + 3):
        guess = f"{t % 1000000:06d}"
        r = c.post("/api/password-reset/confirm",
                   json={"email": email, "code": guess, "password": password})
        assert r.status_code != 200, f"reset code {guess} was derived from the clock"


def test_sr08_logout_ends_session():
    bob = api("bob")
    bob.post("/api/logout")
    assert bob.get("/api/me").status_code == 401


def test_sr09_passwords_stored_with_argon2():
    # TaskHub itself stores no passwords ...
    columns = sql("SELECT column_name FROM information_schema.columns WHERE table_name = 'users'")
    assert not [c for c in columns if "password" in c]
    # ... and Keycloak stores every password with Argon2
    admin = httpx.post(IDP.replace("/realms/taskhub", "/realms/master") + "/protocol/openid-connect/token",
                       data={"grant_type": "password", "client_id": "admin-cli", "username": "admin",
                             "password": ENV.get("KEYCLOAK_ADMIN_PASSWORD", "")}).json()["access_token"]
    kc = httpx.Client(base_url=IDP.replace("/realms/", "/admin/realms/"),
                      headers={"Authorization": f"Bearer {admin}"})
    algorithms = {json.loads(cred["credentialData"])["algorithm"]
                  for user in kc.get("/users", params={"max": 1000}).json()
                  for cred in kc.get(f"/users/{user['id']}/credentials").json()
                  if cred["type"] == "password"}
    assert algorithms == {"argon2"}


# ---------------------------------------------------------------- secrets and admin access
SECRET = re.compile(r"""(?ix)
    (password|passwd|secret|api_key|token)\w*\s*[:=]\s*(["'])(?!\$\{)[^"'\s]{8,}\2   # NAME = "literal"
  | ^\s*\w*(password|secret|key|token)\w*:\s*(?=\S*\d)[^\s"'$({]{8,}\s*$   # YAML  NAME: value with a digit
  | ://[^/\s:@]+:[^/\s@$]+@                                                # credentials in a URL
""")


def test_sr10_no_secrets_in_repository():
    files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True,
                           text=True).stdout.split()
    hits = []
    for name in files:
        if name.startswith(("tests/", "attacker/", "db/seed.sql")) or name.endswith(".md"):
            continue          # lab tools, demo users and documentation, not the product
        for no, line in enumerate((REPO / name).read_text(errors="ignore").splitlines(), 1):
            if SECRET.search(line):
                hits.append(f"{name}:{no}")
    assert hits == []


def test_sr11_no_static_admin_key():
    r = httpx.get(f"{BASE}/api/admin/users", headers={"X-Admin-Key": "nl-adm-7f3c9e2a51b84d06"},
                  verify=CA)
    assert r.status_code in (401, 403)
    users = support().get("/api/admin/users").json()
    assert not [u for u in users if "password_hash" in u or "reset_code" in u]


# ---------------------------------------------------------------- input handling
def test_sr12_upload_cannot_escape_directory():
    bob = api("bob")
    bob.post(f"/api/tasks/{NORDLICHT_TASK}/attachments",
             files={"file": ("../sr12-escape.txt", b"outside", "text/plain")})
    escaped = compose("exec", "-T", "api", "ls", "/data")
    assert "sr12-escape.txt" not in escaped


def test_sr13_no_stack_traces():
    r = api("bob").get("/api/search", params={"q": "'"})
    assert "Traceback" not in r.text
    assert "SELECT" not in r.text


# ---------------------------------------------------------------- client
def test_sr16_cli_verifies_tls_and_protects_token(tmp_path, monkeypatch):
    tree = ast.parse(CLI_SOURCE.read_text())
    insecure = [n for n in ast.walk(tree) if isinstance(n, ast.keyword)
                and n.arg == "verify" and isinstance(n.value, ast.Constant)
                and n.value.value is False]
    assert insecure == [], "the client switches off certificate checks"
    from taskhub_cli import main as cli
    monkeypatch.setattr(cli, "CONFIG", str(tmp_path / "config.json"))
    cli.save_config({"server": BASE, "token": "x"})
    assert stat.S_IMODE(os.stat(cli.CONFIG).st_mode) & 0o077 == 0


def test_sr17_cli_uses_no_shell():
    tree = ast.parse(CLI_SOURCE.read_text())
    shell = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.keyword)
             and n.arg == "shell" and getattr(n.value, "value", False) is True]
    assert shell == []


def test_sr14_no_known_vulnerable_dependencies(tmp_path):
    """SR-14: the image that runs - not requirements.txt - has no open known vulnerabilities."""
    image = re.search(r"image: (taskhub-api:\S+)", (REPO / "compose.yaml").read_text()).group(1)
    version = image.split(":")[1]
    sbom = tmp_path / "sbom.cdx.json"
    subprocess.run(["syft", "scan", f"docker:{image}", "-q", "-o", f"cyclonedx-json={sbom}"],
                   check=True, timeout=300, env={**os.environ, "SYFT_FILE_METADATA_SELECTION": "none",
                                                   "SYFT_CHECK_FOR_APP_UPDATE": "false"})
    vex = REPO / "sbom" / "vex" / f"taskhub-{version}.vex.cdx.json"
    audit = subprocess.run(["python", str(REPO / "sbom" / "audit.py"), str(sbom),
                            *([str(vex)] if vex.exists() else [])],
                           capture_output=True, text=True, timeout=300)
    assert "Python components checked" in audit.stdout, audit.stderr
    assert audit.returncode == 0, audit.stdout


def test_sr15_release_is_signed():
    # the pipeline: no pull_request_target, every action pinned to a full commit SHA
    for workflow in (REPO / "ci" / "github").glob("*.yml"):
        text = workflow.read_text()
        assert "pull_request_target" not in text, workflow.name
        for ref in re.findall(r"uses:\s*(\S+)", text):
            assert re.search(r"@[0-9a-f]{40}$", ref), f"{workflow.name}: {ref} is not pinned"
    # the build: every dependency pinned and hash-checked
    lock = (REPO / "api" / "requirements.txt").read_text()
    packages = re.findall(r"^([A-Za-z0-9_.-]+)==", lock, re.M)
    assert packages and lock.count("--hash=sha256:") >= len(packages)
    assert "--require-hashes" in (REPO / "api" / "Dockerfile").read_text()
    # the client: accepts only updates signed with the release key
    from taskhub_cli import release
    data = (REPO / "tests" / "data" / "release-sample.txt").read_bytes()
    bundle = (REPO / "tests" / "data" / "release-sample.txt.sigstore.json").read_text()
    release.verify(data, bundle)
    with pytest.raises(release.InvalidRelease):
        release.verify(data.replace(b"one byte", b"one bite"), bundle)
    # ... and only if the signed package really is the newer version it claims to be (Chapter 16)
    def wheel(version):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr(f"taskhub_cli-{version}.dist-info/METADATA",
                       f"Metadata-Version: 2.1\nName: taskhub-cli\nVersion: {version}\n")
        return buffer.getvalue()
    release.check_version(wheel("1.8.0"), "1.8.0", "1.7.1")
    for package, offered in (("1.5.0", "9.9.9"), ("1.5.0", "1.5.0")):
        with pytest.raises(release.InvalidRelease):
            release.check_version(wheel(package), offered, "1.7.1")


# ---------------------------------------------------------------- logging, availability, runtime
def test_sr18_security_events_are_logged():
    token("lockout-test@nordlicht.example", "wrong-password-sr18")        # failed login at Keycloak
    api("bob").get(f"/api/tasks/{ACME_TASK}")                             # failed authorization
    time.sleep(1)
    keycloak = compose("logs", "--since", "30s", "--no-log-prefix", "keycloak")
    assert re.search(r'type="LOGIN_ERROR".*username="lockout-test@nordlicht.example"', keycloak)
    events = [json.loads(line) for line in
              compose("logs", "--since", "30s", "--no-log-prefix", "api").splitlines()
              if line.startswith('{"time"')]
    denied = [e for e in events if e["event"] == "access_denied"
              and e.get("user") == "bob@nordlicht.example" and e.get("object_id") == ACME_TASK]
    assert denied, "failed authorization was not logged"
    assert denied[-1]["time"].endswith("+00:00") and denied[-1]["ip"] and denied[-1]["path"]


def test_sr19_upload_size_is_limited():
    big = b"0" * (11 * 1024 * 1024)            # 11 MB; the documented limit is 10 MB
    r = api("bob").post(f"/api/tasks/{NORDLICHT_TASK}/attachments",
                        files={"file": ("big.bin", big, "application/octet-stream")})
    assert r.status_code == 413


def test_sr20_api_container_not_root():
    assert compose("exec", "-T", "api", "id", "-u").strip() not in ("", "0")


# ---------------------------------------------------------------- vulnerability handling (Chapter 16)
def test_sr21_vulnerabilities_can_be_reported():
    # security.txt (RFC 9116): a contact, and an expiry date in the future but less than a year away
    r = api().get("/.well-known/security.txt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    fields = [line.split(": ", 1) for line in r.text.splitlines() if ": " in line]
    assert any(k == "Contact" for k, _ in fields)
    expires = datetime.datetime.fromisoformat(dict(fields)["Expires"].replace("Z", "+00:00"))
    days = (expires - datetime.datetime.now(datetime.timezone.utc)).days
    assert 0 < days <= 366, f"security.txt expires in {days} days"
    # the policy behind it
    policy = (REPO / "docs" / "disclosure-policy.md").read_text()
    for section in ("How to report", "What happens next", "Safe harbour"):
        assert section in policy
    # every advisory passes the CSAF schema validation (exit code 4 = no remote validator configured)
    for advisory in (REPO / "advisories" / "csaf").rglob("*.json"):
        result = subprocess.run(["csaf_validator", str(advisory)], capture_output=True, text=True)
        assert result.returncode & ~4 == 0, result.stdout + result.stderr
