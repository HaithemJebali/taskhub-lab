# TaskHub log inventory (ASVS 16.1.1)

| Source | Where | Format | Events | Retention |
| --- | --- | --- | --- | --- |
| TaskHub API | stdout of the `api` container | JSON, one event per line, UTC | see below | 90 days in the log platform |
| TaskHub API access log | stdout (uvicorn) | text | every request: client address, method, path, status | 30 days |
| Keycloak | stdout of the `keycloak` container | text, `type="..."` key-value pairs | LOGIN, LOGIN_ERROR, LOGOUT, CODE_TO_TOKEN, admin events | 90 days |
| PostgreSQL | stdout of the `db` container | text | errors, connection failures | 30 days |

## TaskHub security events

| Event | Outcome | Meaning | Fields besides time, ip, method, path |
| --- | --- | --- | --- |
| `login` | success | web session created | user, user_id, channel |
| `logout` | success | session ended by the user | user, user_id, channel |
| `session_ended_by_idp` | success | Keycloak ended a session (logout, password change, admin) | subject |
| `authn_failed` | failure | missing, invalid, expired or revoked token or web session | reason |
| `access_denied` | failure | object of another customer, nonexistent object, or missing role | user, object, object_id, exists / required_role |
| `csrf_rejected` | failure | form post without the session's CSRF token | user |
| `input_rejected` | failure | request failed validation, e.g. unknown fields | errors (location and type only) |
| `rate_limited` | failure | client exceeded the request limit (first refusal per window) | client_kind |
| `upload_rejected` | failure | attachment too large | user, task_id, reason |
| `attachment_added` | success | attachment stored | user, task_id, attachment_id, size |
| `task_changed` | success | task fields changed | user, task_id, fields (names only) |
| `admin_list_users` | success | admin function used | user (client of the service account) |

Never logged: passwords, tokens, cookies, CSRF tokens, task and comment contents, file contents.
Personal data in logs: e-mail addresses and IP addresses - covered by the privacy notice; access limited to operations and security staff.
