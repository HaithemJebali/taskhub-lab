# TaskHub technical documentation (CRA Annex VII)

`build.py` assembles the technical documentation of one release in `out/taskhub-<version>/` from the
evidence in this repository. The documentation is kept for ten years after the release (CRA
Article 13(13)) and given to market surveillance authorities on request. This file says where each
part required by Annex VII comes from.

| Annex VII | Content | Source |
|---|---|---|
| 1 | General description: intended purpose, versions, user information and instructions (Annex II) | `docs/security-guide.md`, `docs/support-policy.md`, release notes |
| 2(a) | Design, development and production, including system architecture and how components interact | Chapter 2 architecture and data flow diagram, `threatmodel/` |
| 2(b) | Vulnerability handling: SBOM, coordinated disclosure policy, contact address, secure distribution of updates | `sbom/`, `docs/vulnerability-policy.md`, `docs/disclosure-policy.md`, `ci/release.yml`, `advisories/` |
| 2(c) | Production and monitoring processes and their validation | `ci/ci.yml`, `ci/release.yml`, `reports/security-scan.txt`, repository settings (below) |
| 3 | Cybersecurity risk assessment (Article 13(2)) and how Annex I Part I applies | `threatmodel/threats.yaml`, `threatmodel/requirements.yaml`, `reports/trace.txt`, `annex-i.md` |
| 4 | Information taken into account to determine the support period | `docs/support-policy.md` (reasoning below) |
| 5 | Harmonised standards, common specifications or other specifications applied | below |
| 6 | Reports of the tests carried out to verify conformity with Annex I | `reports/tests.xml`, `reports/*.txt` |
| 7 | EU declaration of conformity | `declaration-of-conformity.md`, signed |
| 8 | SBOM, on reasoned request of a market surveillance authority | `sbom/taskhub-api.cdx.json`, `sbom/taskhub-cli.cdx.json` |

## Classification and conformity assessment

TaskHub is a product with digital elements that is not listed in Annex III or IV (it is neither an
important nor a critical product). Conformity is assessed by internal control (module A, Annex VIII):
Nordlicht assesses conformity itself, without a notified body. The cloud service is the remote data
processing solution of the self-hosted edition and CLI and is assessed together with them.

## Support period

TaskHub 1.x: security updates until December 2031. Reasons: customers use task management software for
many years (Nordlicht's own customer data: median contract length above six years); the components
(Python, FastAPI, PostgreSQL, Keycloak) have active maintenance; the support period is at least the five
years that CRA Article 13(8) sets as the rule.

## Standards and specifications applied

- OWASP ASVS 5.0, level 2: requirements and verification (Appendix C of the book)
- NIST SP 800-218 (SSDF) for the development process
- ISO/IEC 29147 and ISO/IEC 30111 for vulnerability disclosure and handling
- EN 40000-1-2:2026 for principles, risk management and lifecycle activities
- RFC 9116 (security.txt), OASIS CSAF 2.0, CycloneDX 1.6 (ECMA-424)

No harmonised standard for the CRA had been cited in the Official Journal when this release was
assessed, so no presumption of conformity is claimed; the standards above are applied as state of the art.
Re-check this list for every release.

## Repository and pipeline settings (Chapter 12)

These settings live in GitHub, not in Git. Export or screenshot them for every release and add them
to `out/taskhub-<version>/settings/`:

- branch protection on `main`: pull request with at least one review, required checks `static` and
  `acceptance`, no force pushes, no deletion
- tag protection for `v*`: only maintainers create release tags
- environment `release`: required reviewers; the signing key and password exist only there
- Actions: "Require approval for all outside collaborators" for workflow runs from forks;
  default token permissions read-only
