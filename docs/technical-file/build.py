"""Builds the technical documentation of a TaskHub release from the evidence in the repository (Chapter 17).

    python docs/technical-file/build.py

Needs the lab running (docker compose up -d) and pytest, syft, pip-audit, semgrep, bandit, gitleaks and
csaf_validator on the PATH. Writes docs/technical-file/out/taskhub-<version>/ and fails if a step fails
or if any evidence named in annex-i.yaml is missing.
"""
import datetime
import pathlib
import re
import shutil
import subprocess
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]
VERSION = re.search(r"image: taskhub-api:(\S+)", (REPO / "compose.yaml").read_text()).group(1)
OUT = REPO / "docs" / "technical-file" / "out" / f"taskhub-{VERSION}"
failed = []


def run(name, command, cwd=REPO, ok=(0,)):
    """Runs one evidence-producing step and keeps its output as a report."""
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    (OUT / "reports" / name).write_text(result.stdout + result.stderr)
    status = "ok" if result.returncode in ok else f"FAILED (exit {result.returncode})"
    if result.returncode not in ok:
        failed.append(name)
    print(f"  {name:20} {status}")


def copy(source, target=None):
    source, target = REPO / source, OUT / (target or source)
    target.parent.mkdir(parents=True, exist_ok=True)
    (shutil.copytree if source.is_dir() else shutil.copy2)(source, target)


shutil.rmtree(OUT, ignore_errors=True)
(OUT / "reports").mkdir(parents=True)
print(f"TaskHub {VERSION}: collecting evidence")
for path in ("threatmodel/threats.yaml", "threatmodel/requirements.yaml", "docs/vulnerability-policy.md",
             "docs/disclosure-policy.md", "docs/support-policy.md", "docs/security-guide.md",
             "docs/cra-reporting.md", "monitoring/log-inventory.md", "advisories"):
    copy(path)
copy("sbom/vex", "vex")
copy("docs/technical-file/README.md", "README.md")
copy("docs/technical-file/declaration-of-conformity.md", "declaration-of-conformity.md")
copy("ci/github", "ci")

run("trace.txt", [sys.executable, "trace.py"], cwd=REPO / "threatmodel")
run("tests.txt", [sys.executable, "-m", "pytest", "tests/test_security.py", "-q", "--tb=short",
                  f"--junitxml={OUT / 'reports' / 'tests.xml'}"])
run("security-scan.txt", ["sh", "scripts/security-scan.sh"])
run("sbom.txt", ["sh", "sbom/make-sbom.sh", VERSION])
(OUT / "sbom").mkdir(exist_ok=True)
for part in ("api", "cli"):
    shutil.copy2(REPO / "sbom" / "out" / f"taskhub-{part}-{VERSION}.cdx.json", OUT / "sbom" / f"taskhub-{part}.cdx.json")
vex = REPO / "sbom" / "vex" / f"taskhub-{VERSION}.vex.cdx.json"
run("sbom-audit.txt", [sys.executable, "sbom/audit.py", str(OUT / "sbom" / "taskhub-api.cdx.json"),
                       *([str(vex)] if vex.exists() else [])])
run("csaf.txt", ["csaf_validator", *map(str, (REPO / "advisories" / "csaf").rglob("*.json"))], ok=(0, 4))

# Annex I: every requirement, its status and its evidence
annex = yaml.safe_load((REPO / "docs" / "technical-file" / "annex-i.yaml").read_text())
lines = [f"# TaskHub {VERSION} – CRA Annex I", "",
         f"Generated {datetime.date.today().isoformat()} by docs/technical-file/build.py.", "",
         "| Requirement | Status | Measure | Evidence |", "|---|---|---|---|"]
missing = []
for item in annex["part_1"] + annex["part_2"]:
    for evidence in item["evidence"]:
        if not (OUT / evidence).exists():
            missing.append(f"{item['id']}: {evidence}")
    measure = item["measure"] + (f" ({', '.join(item['sr'])})" if item.get("sr") else "")
    if item.get("justification"):
        measure += f". *{item['justification']}*"
    lines.append(f"| {item['id']} {item['requirement']} | {item['status']} | {measure} | "
                 + ", ".join(f"`{e}`" for e in item["evidence"]) + " |")
(OUT / "annex-i.md").write_text("\n".join(lines) + "\n")

statuses = [item["status"] for item in annex["part_1"] + annex["part_2"]]
print(f"Annex I: {len(statuses)} requirements, {statuses.count('met')} met, "
      f"{statuses.count('partly met')} partly met, {len(missing)} evidence files missing")
for m in missing:
    print(f"  missing: {m}")
if failed or missing:
    sys.exit(f"technical file INCOMPLETE: {', '.join(failed + missing)}")
print(f"technical file complete: {OUT.relative_to(REPO)}")
