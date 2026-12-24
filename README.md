# TaskHub lab

Companion code for **Securing Software Products** (Hands-On Product Security, Book 2) by Haithem Jebali.

> **Warning: TaskHub is insecure on purpose.** It contains SQL injection, broken access control,
> hard-coded secrets and other flaws for you to find, exploit and fix. Run it only on your own
> machine or in an isolated lab network. Never deploy it where others can reach it, and never
> reuse its passwords and keys anywhere. All secrets in this repository are fake.

## Quick start

```text
git checkout ch02
mkdir -p attacker/work
docker compose up -d --build
```

Then open http://localhost:8000 and sign in as `carol@nordlicht.example` / `Carol#2024`.
From tag `ch08` on, copy `.env.example` to `.env` and fill in random values first; the
accounts then live in Keycloak, with the passwords listed in `keycloak/realm-taskhub.json`.
`docker compose down -v` resets the lab.

## Chapter states

Each tag is the state of the lab at the end of a chapter:

| Tag | Content |
| --- | --- |
| `ch02` | TaskHub 1.0, as built in Chapter 2 |
| `ch03` | plus the threat model (`threatmodel/`) |
| `ch04` | plus security requirements and acceptance tests (`tests/`) |
| `ch05` | plus the web attacks of Chapter 5 (`attacker/work/`) |
| `ch06` | plus the API attacks of Chapter 6 |
| `ch07` | plus the supply chain lab (`supplychain/`, `ci/insecure-workflow.yml`) |
| `ch08` | TaskHub 1.1: login with Keycloak, access control (needs `.env`, see `.env.example`) |
| `ch09` | TaskHub 1.2: injection, XSS, CSRF, uploads, error handling fixed |
| `ch10` | TaskHub 1.3: TLS, secrets with SOPS, Argon2, key rotation (run `scripts/lab-ca.sh` first) |
| `ch11` | TaskHub 1.4: hardened containers, limits, Kubernetes manifests (`k8s/`) |
| `ch12` | TaskHub 1.5: hash-locked dependencies, secure pipelines (`ci/github/`), signed client updates |
| `ch13` | TaskHub 1.6: security event log, Keycloak events, detection rules (`monitoring/`) |
| `ch14` | plus automated security tests: Semgrep rules, Bandit, gitleaks, pip-audit, ZAP (`scripts/security-scan.sh`) |
| `ch15` | TaskHub 1.7: updated dependencies, SBOMs and VEX (`sbom/`), vulnerability policy (`docs/`) |
| `ch16` | TaskHub 1.7.1: CLI downgrade fixed, disclosure policy, security.txt, CSAF advisory (`advisories/`), CRA reporting playbook |
| `ch17` | plus support policy, security guide and the technical file (`docs/technical-file/build.py`) |

`git diff ch02 ch03` shows what a chapter changed.

## Reporting problems

The vulnerabilities are by design, so please don't report them. Errors in the book or
in the lab instructions are welcome as GitHub issues. See SECURITY.md.

## License

The code in this repository is licensed under the MIT License (see LICENSE).
The book text is not part of this repository and remains under the author's copyright.

`ci/insecure-workflow.yml` is the insecure pipeline of Chapter 7. It is deliberately not in
`.github/workflows`, so GitHub never runs it. Do not move it there.
