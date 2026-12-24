"""Fails if a Kubernetes manifest loses its hardening (Chapters 11 and 14).

    python k8s/check.py k8s/*.yaml
"""
import sys

import yaml

# Reviewed exceptions: (workload, check) -> reason. Each one is printed on every run.
ACCEPTED = {
    ("keycloak", "readonly"): "start-dev rebuilds Keycloak at start and writes to its installation directory; "
                              "production uses an optimized image (kc.sh build) with a read-only root file system",
}
problems = []
for name in sys.argv[1:]:
    for doc in yaml.safe_load_all(open(name)):
        if not doc:
            continue
        kind, meta = doc.get("kind"), doc.get("metadata", {})
        where = f"{name}: {kind} {meta.get('name')}"
        if kind == "Namespace":
            if meta.get("labels", {}).get("pod-security.kubernetes.io/enforce") != "restricted":
                problems.append(f"{where}: Pod Security 'restricted' is not enforced")
        if kind not in ("Deployment", "StatefulSet", "DaemonSet", "Job", "Pod"):
            continue
        pod = doc["spec"] if kind == "Pod" else doc["spec"]["template"]["spec"]
        ctx = pod.get("securityContext", {})
        if ctx.get("runAsNonRoot") is not True:
            problems.append(f"{where}: runAsNonRoot is not true")
        if ctx.get("seccompProfile", {}).get("type") not in ("RuntimeDefault", "Localhost"):
            problems.append(f"{where}: no seccomp profile")
        if pod.get("automountServiceAccountToken") is not False:
            problems.append(f"{where}: service account token is mounted")
        for c in pod.get("containers", []) + pod.get("initContainers", []):
            sc, cw = c.get("securityContext", {}), f"{where} container {c['name']}"
            if sc.get("allowPrivilegeEscalation") is not False:
                problems.append(f"{cw}: allowPrivilegeEscalation is not false")
            if sc.get("readOnlyRootFilesystem") is not True:
                reason = ACCEPTED.get((meta.get("name"), "readonly"))
                if reason:
                    print(f"accepted: {cw}: root file system is writable - {reason}")
                else:
                    problems.append(f"{cw}: root file system is writable")
            if "ALL" not in sc.get("capabilities", {}).get("drop", []):
                problems.append(f"{cw}: capabilities are not dropped")
            if not {"cpu", "memory"} <= set(c.get("resources", {}).get("limits", {})):
                problems.append(f"{cw}: no CPU or memory limit")
for p in problems:
    print(p)
print(f"{len(sys.argv) - 1} files checked, {len(problems)} problems")
sys.exit(1 if problems else 0)
