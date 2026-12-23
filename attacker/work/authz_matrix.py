"""Checks who can read what: every user against every project and task (GET only)."""
import httpx

API = "https://api:8000"
TOKEN_URL = "http://keycloak:8080/realms/taskhub/protocol/openid-connect/token"
USERS = {"bob": ("bob@nordlicht.example", "Bob-Berg-Lab-2026"),       # TaskHub 1.1 lab accounts
         "carol": ("carol@nordlicht.example", "Carol-Chen-Lab-26"),
         "dave": ("dave@acme.example", "Dave-Acme-Lab-26")}
MEMBER_OF = {"bob": {1}, "carol": {1}, "dave": {2}}     # from seed.sql
TASK_PROJECT = {1: 1, 2: 1, 3: 2, 4: 2}

checks = []                                  # (url, project the object belongs to)
for pid in (1, 2):
    checks += [(f"/api/projects/{pid}/tasks", pid), (f"/projects/{pid}", pid)]
for tid, pid in TASK_PROJECT.items():
    checks += [(f"/api/tasks/{tid}", pid), (f"/api/tasks/{tid}/comments", pid),
               (f"/tasks/{tid}", pid)]

tokens = {user: httpx.post(TOKEN_URL, data={"grant_type": "password", "client_id": "taskhub-tests",
                                            "username": e, "password": p}).json()["access_token"]
          for user, (e, p) in USERS.items()}

print(f"{'request':28}" + "".join(f"{u:>8}" for u in USERS))
violations = missing = 0
for url, pid in checks:
    row = f"{url:28}"
    for user, token in tokens.items():
        status = httpx.get(API + url, headers={"Authorization": f"Bearer {token}"},
                           verify=False).status_code            # the attacker does not care
        allowed = pid in MEMBER_OF[user]
        bad, denied = status == 200 and not allowed, status != 200 and allowed
        violations += bad
        missing += denied
        row += f"{status:>7}{'!' if bad else '?' if denied else ' '}"
    print(row)
print(f"\n{violations} requests returned data the user must not see (marked !)")
print(f"{missing} requests refused data the user may see (marked ?)")
