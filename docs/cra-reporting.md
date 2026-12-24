# CRA reporting playbook – TaskHub

Owner: product security lead (decides), managing director (informed before every submission).
Legal basis: Regulation (EU) 2024/2847 (Cyber Resilience Act), Article 14, applicable since
11 September 2026 to all TaskHub versions on the market, including those released before that date.

## 1. Is it reportable?

| Question | If yes |
|---|---|
| Is there reliable evidence that someone exploited a vulnerability in TaskHub **without permission of the system owner** – in our cloud service, at a customer, anywhere? | **Actively exploited vulnerability** – report |
| Has an incident affected the security of TaskHub itself – its ability to protect data or functions – or allowed malicious code into TaskHub or its updates (for example a compromised build or signing key)? | **Severe incident** – report |
| Only a report, a proof of concept, a scanner finding, or exploitation by the finder during authorised testing? | Not reportable under Art. 14. Handle under `docs/vulnerability-policy.md` and `docs/disclosure-policy.md`. |

When in doubt, the product security lead decides within the first hour and records the reasoning
in the incident ticket. The clock starts when Nordlicht *becomes aware* – the time the evidence
reached anyone at Nordlicht, not the time the decision was taken.

## 2. Where

- Through the CRA Single Reporting Platform (SRP) of ENISA: https://portal.cra-srp.enisa.europa.eu/
- Addressed to the CSIRT designated as coordinator of the Member State of our main establishment:
  for Nordlicht (Germany) the **BSI**. The SRP forwards to ENISA at the same time.
- Accounts: the primary and the secondary assigned representatives are registered with EU Login
  and multi-factor authentication. Their names are in the on-call handbook. Test the logins every quarter.

## 3. When and what

| Stage | Deadline | Content |
|---|---|---|
| Early warning | without undue delay, **at the latest 24 hours** after becoming aware | that it happened; for a vulnerability, the Member States in which TaskHub is available, if known; for an incident, whether unlawful or malicious acts are suspected |
| Notification | **at the latest 72 hours** after becoming aware | the product and versions; the general nature of the exploit and the vulnerability; corrective or mitigating measures taken and those users can take; how sensitive the information is |
| Final report | vulnerability: **at the latest 14 days** after a fix or mitigation is available; severe incident: **one month** after the notification | description, severity and impact; information about the malicious actor, if known; details of the security update or other corrective measures; for an incident, the likely root cause |

Templates for all three stages are in the incident ticket template. Fill in what is known; an
early warning with gaps is on time, a complete one a day late is not.

## 4. Users

After becoming aware, inform the affected customers – and where appropriate all customers – about
the vulnerability or incident and the measures they can take (Art. 14(8)), in a structured,
machine-readable format: a CSAF advisory (`advisories/csaf/`) plus an e-mail to the security
contacts of all cloud and self-hosted customers. Do not wait for the final report.

## 5. Components

If the vulnerability is in a component that someone else maintains (an open source library, the base
image, Keycloak), report it to that maintainer too, with the fix or a proposal if we have one (Art. 13(6)).

## 6. Exercise

Run through this playbook with a made-up case twice a year: who is called, who logs in to the SRP,
how long the early warning takes. Write down what took longer than planned.
