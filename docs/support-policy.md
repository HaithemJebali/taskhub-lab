# TaskHub support policy

Applies to: TaskHub self-hosted edition (container images), TaskHub CLI, and the TaskHub cloud service.
Published with every release and on https://nordlicht.example/taskhub/support.

## Support period

| Version line | First release | Security updates until | Status |
|---|---|---|---|
| TaskHub 1.x | 2025 | **December 2031** | supported |
| TaskHub 2.x | not released | at least five years after its first release | planned |

The support period of a version line is fixed when its first version is released and is never
shortened. It is at least five years, because customers use task management software for many years
and replace it rarely (CRA Article 13(8)); the reasoning is recorded in the technical documentation.
The end date – month and year – is shown at the time of purchase, in the price list and in this file.

## What "supported" means

- Vulnerabilities are handled under `docs/vulnerability-policy.md`, with the deadlines stated there.
- Security fixes are delivered in the latest minor release of the version line, as patch releases
  (1.7.1, 1.7.2, ...). Updating within a version line is free of charge and never requires a migration
  of data or configuration. Older minor releases do not receive fixes: to stay protected, install the
  latest 1.x release within 90 days of its publication.
- Every security update is announced in a security advisory (CSAF and e-mail to the security contacts).
- Security updates stay available for download for at least ten years after their release, or for the
  rest of the support period if that is longer (CRA Article 13(9)).

## Cloud service

The cloud service always runs the latest release. Nordlicht installs security updates; customers do
not need to act unless an advisory says so. The CLI on customers' machines is the customer's to update:
`taskhub self-update`, or the customer's software distribution.

## End of support

Twelve months before the end of a support period, Nordlicht informs all customers by e-mail and in the
product (a notice in the web front end and the CLI). After the end date, the version line receives no
further updates; a final advisory lists any vulnerabilities known at that time.
