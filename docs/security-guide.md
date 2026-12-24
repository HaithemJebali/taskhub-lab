# TaskHub security guide for operators

Information and instructions for customers who run the TaskHub self-hosted edition (CRA Annex II).
Product: TaskHub 1.7.1 by Nordlicht Software, Fronreute, Germany. Security contact:
security@nordlicht.example. Support period: see `docs/support-policy.md`.

## 1. Intended use and what TaskHub protects

TaskHub is a task management service for teams of one or more organisations ("customers"). It protects
the confidentiality and integrity of projects, tasks, comments and attachments against other customers,
other users without project membership, and attackers on the network. It is not designed to store
data with special legal protection (health data, payment card data) without additional measures.

Foreseeable misuse with security consequences: exposing the database or Keycloak's admin console to the
internet; reusing the lab secrets of the companion repository; running without TLS; disabling the
rate limits. Each is covered below.

## 2. Secure installation

1. Run the published, signed images. Verify the signature before you deploy:
   `cosign verify ghcr.io/nordlicht/taskhub-api:<version> --certificate-identity-regexp '^https://github.com/nordlicht/taskhub/.github/workflows/release.yml@refs/tags/v' --certificate-oidc-issuer https://token.actions.githubusercontent.com`
2. Create your own secrets – database password, Keycloak admin password, client secrets – with at least
   128 bits of randomness, and store them in your secret manager or encrypted with SOPS. Never use the
   values from examples.
3. Use a TLS certificate from your CA for the API and Keycloak. TaskHub refuses plain HTTP for the API.
4. Expose only the API (port 8000) and Keycloak's public endpoints. The database stays on the internal
   network; Keycloak's admin console is reachable only from your administration network.
5. Keep the container settings of the shipped `compose.yaml` or Kubernetes manifests: non-root user,
   read-only file system, no capabilities, resource limits.

## 3. Secure configuration

The defaults are secure. Settings that weaken security, and when you may change them:

| Setting | Default | Change only if |
|---|---|---|
| `TASKHUB_DEBUG` | off | never in production |
| Rate limit (120 requests per minute per client) | on | a load test proves a higher value is needed; never off |
| Upload limit (10 MB) | on | you need larger attachments and have the storage |
| Keycloak brute-force protection, password policy, MFA for admins | on | never weaker |

To return to the original state, redeploy with the shipped configuration files and new secrets.

## 4. Updates

Subscribe the security contact of your organisation to Nordlicht's advisories (CSAF provider at
https://nordlicht.example/.well-known/csaf/provider-metadata.json, or e-mail). Install security updates
within the time the advisory recommends. Update the CLI with `taskhub self-update` or your software
distribution. Check the SBOM attached to each image (`cosign download attestation`) against your own
vulnerability management.

## 5. Logging and monitoring

TaskHub writes security events as JSON to standard output; Keycloak writes authentication events.
Collect both in your log platform, keep them for at least 90 days, and restrict who may read them – they
contain e-mail and IP addresses. The event list and suggested detection rules are in
`monitoring/log-inventory.md` and `monitoring/detect.py`.

## 6. Data export and secure removal

- Export: every user can read their projects, tasks and comments through the API; administrators can
  export the database with `pg_dump`.
- Removal of a user: delete the user in Keycloak (ends all sessions); their tasks and comments remain
  in the projects they belong to and are reassigned by a project owner.
- Decommissioning an installation: export what you need, then remove all data and settings with
  `docker compose down -v` (or delete the namespace and its persistent volumes in Kubernetes), delete the
  secrets from your secret manager, and revoke the TLS certificates. Backups follow your own retention.

## 7. Reporting a vulnerability

See `docs/disclosure-policy.md` or https://taskhub.nordlicht.example/.well-known/security.txt.
