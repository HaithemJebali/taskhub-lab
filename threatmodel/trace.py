"""Checks the trace: threat -> requirement -> test."""
import re
import sys

import yaml

threats = {t["id"]: t for t in yaml.safe_load(open("threats.yaml"))}
reqs = yaml.safe_load(open("requirements.yaml"))
tests = set(re.findall(r"^def (test_\w+)", open("../tests/test_security.py").read(), re.M))

covered = {tid for r in reqs for tid in r["threats"]}
problems = 0
for tid, t in sorted(threats.items()):
    risky = t["likelihood"] * t["impact"] >= 6
    if risky and tid not in covered and "accepted" not in t:
        print(f"{tid}: high risk, but no requirement")
        problems += 1
for r in reqs:
    if r["test"] not in tests and "planned" in r:
        print(f"{r['id']}: test planned for chapter {r['planned']}")
    elif r["test"] not in tests:
        print(f"{r['id']}: test {r['test']} does not exist")
        problems += 1
print(f"{len(reqs)} requirements, {len(covered)} threats covered, {problems} problems")
sys.exit(1 if problems else 0)
