"""Checks the Python components of a CycloneDX SBOM for known vulnerabilities (Chapter 15).

    python sbom/audit.py sbom/out/taskhub-api-1.7.0.cdx.json [sbom/vex/taskhub-1.7.0.vex.cdx.json]

The SBOM, not requirements.txt, is the list of what ships - including what nobody asked for.
pip-audit looks every pypi component up; statements in the VEX file mark vulnerabilities that were
analysed and do not affect the product. Exit code 1 if any vulnerability remains open.
"""
import json
import subprocess
import sys
import tempfile

CLOSED = {"not_affected", "false_positive", "resolved"}

sbom = json.load(open(sys.argv[1]))
pins = sorted({f"{c['name']}=={c['version']}" for c in sbom.get("components", [])
               if c.get("purl", "").startswith("pkg:pypi/")})
others = sum(1 for c in sbom.get("components", []) if c.get("purl") and not c["purl"].startswith("pkg:pypi/"))

vex = {}
if len(sys.argv) > 2:
    for v in json.load(open(sys.argv[2])).get("vulnerabilities", []):
        for a in v.get("affects", []):
            package = a["ref"].split("pkg:pypi/")[-1].split("@")[0]
            vex[(v["id"], package)] = v["analysis"]

with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
    f.write("\n".join(pins) + "\n")
    f.flush()
    result = subprocess.run(["pip-audit", "-r", f.name, "--no-deps", "--disable-pip", "-f", "json",
                             "--progress-spinner", "off"], capture_output=True, text=True)
report = json.loads(result.stdout)

open_count, seen = 0, set()
for dep in report["dependencies"]:
    for v in dep.get("vulns", []):
        ids = [v["id"], *v.get("aliases", [])]
        cve = next((i for i in ids if i.startswith("CVE-")), v["id"])
        if (cve, dep["name"]) in seen:
            continue                                   # pip-audit lists some advisories twice
        seen.add((cve, dep["name"]))
        analysis = next((vex[(i, dep["name"])] for i in ids if (i, dep["name"]) in vex), None)
        state = analysis["state"] if analysis else "open"
        if state not in CLOSED:
            open_count += 1
        fix = ", ".join(v["fix_versions"][:1]) or "no fix"
        print(f"{state:13} {dep['name']:18} {dep['version']:9} {cve:16} fixed in {fix}")
print(f"{len(pins)} Python components checked ({others} other components not checked here), "
      f"{len(seen)} vulnerabilities, {open_count} open")
sys.exit(1 if open_count else 0)
