# Security policy for TaskHub (coordinated vulnerability disclosure)

<!-- In a product repository this file is SECURITY.md at the top level, where GitHub shows it.
     In the lab repository that place belongs to the lab's own policy. -->

Nordlicht Software takes the security of TaskHub seriously. If you believe you have found a
vulnerability in TaskHub – the API, the web front end, the CLI, the container images or this
repository – please tell us. This policy explains how, and what you can expect from us.

## How to report

- E-mail **security@nordlicht.example**, encrypted with our key at
  https://nordlicht.example/security/pgp-key.asc if you can, or
- use GitHub's private vulnerability reporting ("Report a vulnerability" on the Security tab).

Please do **not** open a public issue. Tell us which version you tested, what you did, what happened,
and how we can reproduce it. A proof of concept helps; a polished report does not matter.

## What happens next

| Step | Our commitment |
|---|---|
| Acknowledgement | within 2 working days, by a person, with a tracking number |
| First assessment | within 5 working days: do we agree it is a vulnerability, and how severe it is |
| Updates | at least every 14 days until the fix is released |
| Fix | within the deadlines of our vulnerability policy (`docs/vulnerability-policy.md`) |
| Publication | a security advisory (CSAF and human-readable) when the fix is available |

We coordinate the publication date with you. Our default is publication when the fix is available,
and no later than 90 days after your report, unless we agree otherwise. If the vulnerability is
being exploited, we may publish earlier to protect users, and we will tell you before we do.

We name you in the advisory and on https://nordlicht.example/security/thanks, unless you prefer to
stay anonymous. We do not pay bounties at present.

## Safe harbour

We will not take legal action against anyone who, in good faith:

- tests only their own TaskHub installation or the demo at https://demo.taskhub.nordlicht.example,
- does not access, change or delete data of other users beyond what is needed to show the problem,
- does not degrade the service for others (no denial-of-service testing on shared systems),
- gives us reasonable time to fix the problem before telling anyone else.

## Scope

In scope: all supported TaskHub versions (see `docs/support-policy.md`) and this repository.
Out of scope: social engineering, physical attacks, reports from automated scanners without a
demonstrated impact, and missing best practices without a security consequence.

## Supported versions

Security updates are provided for the versions listed in `docs/support-policy.md`.
