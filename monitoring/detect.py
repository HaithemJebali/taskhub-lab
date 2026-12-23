"""Reads TaskHub and Keycloak logs and reports patterns that look like attacks.

    docker compose logs --no-log-prefix api keycloak | python monitoring/detect.py

A lab version of what a SIEM rule set does: each rule counts events per actor in a time window.
"""
import collections
import datetime
import json
import re
import sys

KEYCLOAK = re.compile(r'^(\S+ \S+) \w+\s+\[org\.keycloak\.events\].*?type="(\w+)"(.*)$')
FIELD = re.compile(r'(\w+)="([^"]*)"')

RULES = [  # name, event, match, actor key, threshold, window (minutes), message
    ("enumeration", "access_denied", lambda e: True, "user", 5, 5,
     "{n} requests for objects that are not theirs - probing for broken access control?"),
    ("brute-force", "LOGIN_ERROR", lambda e: True, "username", 5, 10,
     "{n} failed logins for one account - password guessing?"),
    ("spraying", "LOGIN_ERROR", lambda e: True, "ipAddress", 10, 10,
     "{n} failed logins from one address - password spraying?"),
    ("input-probing", "input_rejected", lambda e: any(x.get("type") == "extra_forbidden"
                                                      for x in e.get("errors", [])), "ip", 3, 10,
     "{n} requests with fields that do not exist - mass assignment probing?"),
    ("token-probing", "authn_failed", lambda e: True, "ip", 10, 10,
     "{n} requests with invalid tokens - stolen or forged tokens?"),
]
NOTIFY = {"admin_list_users": "admin function used by {user}",
          "session_ended_by_idp": "session ended by Keycloak for subject {subject}"}


def parse(line):
    line = line.strip()
    if line.startswith('{"time"'):
        e = json.loads(line)
        e["ts"] = datetime.datetime.fromisoformat(e["time"])
        return e
    m = KEYCLOAK.match(line)
    if m:
        e = dict(FIELD.findall(m.group(3)), event=m.group(2))
        e["ts"] = datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S,%f").replace(
            tzinfo=datetime.timezone.utc)
        return e
    return None


def main():
    seen = collections.defaultdict(list)          # (rule, actor) -> timestamps
    fired = set()
    events = sorted((e for e in map(parse, sys.stdin) if e), key=lambda e: e["ts"])
    for e in events:
        if e["event"] in NOTIFY:
            print(f"{e['ts']:%H:%M:%S} NOTICE  {NOTIFY[e['event']].format_map(collections.defaultdict(str, e))}")
        for name, event, match, key, threshold, window, message in RULES:
            if e["event"] != event or not match(e) or not e.get(key):
                continue
            times = seen[name, e[key]]
            times.append(e["ts"])
            times[:] = [t for t in times if t > e["ts"] - datetime.timedelta(minutes=window)]
            if len(times) >= threshold and (name, e[key]) not in fired:
                fired.add((name, e[key]))
                print(f"{e['ts']:%H:%M:%S} ALERT   [{name}] {key}={e[key]}: "
                      + message.format(n=len(times)))


if __name__ == "__main__":
    main()
