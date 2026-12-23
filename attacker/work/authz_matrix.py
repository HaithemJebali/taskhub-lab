"""Checks who can read what: every user against every project and task (GET only)."""
import httpx

API = "http://api:8000"
USERS = {"bob": ("bob@nordlicht.example", "hunter22"),
         "carol": ("carol@nordlicht.example", "Carol#2024"),
         "dave": ("dave@acme.example", "Dave-Acme-9")}
MEMBER_OF = {"bob": {1}, "carol": {1}, "dave": {2}}     # from seed.sql
TASK_PROJECT = {1: 1, 2: 1, 3: 2, 4: 2}

checks = []                                  # (url, project the object belongs to)
for pid in (1, 2):
    checks += [(f"/api/projects/{pid}/tasks", pid), (f"/projects/{pid}", pid)]
for tid, pid in TASK_PROJECT.items():
    checks += [(f"/api/tasks/{tid}", pid), (f"/api/tasks/{tid}/comments", pid),
               (f"/tasks/{tid}", pid)]

tokens = {user: httpx.post(f"{API}/api/login", json={"email": e, "password": p}).json()["token"]
          for user, (e, p) in USERS.items()}

print(f"{'request':28}" + "".join(f"{u:>8}" for u in USERS))
violations = 0
for url, pid in checks:
    row = f"{url:28}"
    for user, token in tokens.items():
        status = httpx.get(API + url, headers={"Authorization": f"Bearer {token}"},
                           cookies={"session": token}).status_code
        allowed = pid in MEMBER_OF[user]
        bad = status == 200 and not allowed
        violations += bad
        row += f"{status:>7}{'!' if bad else ' '}"
    print(row)
print(f"\n{violations} requests returned data the user must not see (marked !)")
