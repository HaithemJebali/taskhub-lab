-- TaskHub 1.0 -> 1.1: accounts move to Keycloak
BEGIN;
ALTER TABLE users ADD COLUMN sub TEXT UNIQUE;
ALTER TABLE users DROP COLUMN password_hash, DROP COLUMN reset_code, DROP COLUMN is_admin;
DROP TABLE sessions;                 -- every 1.0 session ends with the upgrade
CREATE TABLE web_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    sid        TEXT NOT NULL,
    roles      TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE login_requests (
    state      TEXT PRIMARY KEY,
    verifier   TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE revoked_sessions (
    sid        TEXT PRIMARY KEY,
    revoked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMIT;
