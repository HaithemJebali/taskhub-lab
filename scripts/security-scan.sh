#!/bin/sh
# Runs the static checks of the CI pipeline locally (Chapter 14).
# Needs semgrep, bandit, pip-audit and gitleaks on the PATH.
set -u
status=0
export SEMGREP_ENABLE_VERSION_CHECK=0
step() { echo "== $1"; shift; "$@" || { echo "!! failed: $*"; status=1; }; }

step "Semgrep, TaskHub rules"   semgrep scan --config .semgrep/taskhub.yml --metrics=off --error -q api cli
step "Bandit, medium and high"  bandit -q -r api/app cli/taskhub_cli -ll
step "Secrets in git history"   gitleaks git --no-banner .
step "Kubernetes manifests"     python3 k8s/check.py k8s/*.yaml
step "Known vulnerabilities"    pip-audit -r api/requirements.txt --no-deps --disable-pip --progress-spinner off
exit $status
