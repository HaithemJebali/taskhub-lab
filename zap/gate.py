"""Fails the build for ZAP alerts at or above a risk level, unless they are accepted in zap/accepted.txt."""
import json
import pathlib
import sys

LEVEL = {"Informational": 0, "Low": 1, "Medium": 2, "High": 3}
FAIL_AT = LEVEL["Low"]

report = json.load(open(sys.argv[1]))
accepted = {line.split("#")[0].strip() for line in
            (pathlib.Path(__file__).parent / "accepted.txt").read_text().splitlines()} - {""}
failed = 0
for site in report["site"]:
    for alert in site["alerts"]:
        risk = alert["riskdesc"].split()[0]
        status = "accepted" if alert["pluginid"] in accepted else (
            "FAIL" if LEVEL[risk] >= FAIL_AT else "info")
        failed += status == "FAIL"
        print(f"{status:8} {risk:13} {alert['pluginid']:6} {alert['name']} ({len(alert['instances'])})")
print(f"{failed} alerts fail the build")
sys.exit(1 if failed else 0)
