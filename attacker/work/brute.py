"""Tries a word list against one account and counts how the API answers."""
import collections
import sys
import time

import httpx

API = "http://api:8000"
email = sys.argv[1]
words = [f"Winter{y}{s}" for y in range(2015, 2027) for s in ("", "!", "?", "#")]
words += [f"Summer{y}{s}" for y in range(2015, 2027) for s in ("", "!", "?", "#")]
words *= 5                                  # 480 attempts

answers = collections.Counter()
start = time.time()
with httpx.Client(base_url=API) as c:
    for word in words:
        r = c.post("/api/login", json={"email": email, "password": word})
        answers[r.status_code] += 1
        if r.status_code == 200:
            print(f"found: {word}")
            break
print(f"{sum(answers.values())} attempts in {time.time() - start:.1f} s, answers: {dict(answers)}")
