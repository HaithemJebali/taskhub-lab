-- TaskHub 1.2 database schema
CREATE TABLE users (
    id    SERIAL PRIMARY KEY,
    sub   TEXT UNIQUE,                  -- subject of the user at the identity provider
    email TEXT UNIQUE NOT NULL,
    name  TEXT NOT NULL
);
CREATE TABLE web_sessions (
    token_hash TEXT PRIMARY KEY,        -- SHA-256 of the cookie value, never the value itself
    user_id    INTEGER NOT NULL REFERENCES users(id),
    sid        TEXT NOT NULL,           -- session at the identity provider
    roles      TEXT NOT NULL DEFAULT '',
    csrf       TEXT NOT NULL,           -- token that every form of this session must send
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE login_requests (
    state      TEXT PRIMARY KEY,
    verifier   TEXT NOT NULL,           -- PKCE code verifier
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE revoked_sessions (
    sid        TEXT PRIMARY KEY,
    revoked_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE projects (
    id       SERIAL PRIMARY KEY,
    name     TEXT NOT NULL,
    owner_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE project_members (
    project_id INTEGER NOT NULL REFERENCES projects(id),
    user_id    INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY (project_id, user_id)
);
CREATE TABLE tasks (
    id          SERIAL PRIMARY KEY,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    assignee_id INTEGER REFERENCES users(id),
    due         DATE,
    done        BOOLEAN NOT NULL DEFAULT false
);
CREATE TABLE comments (
    id         SERIAL PRIMARY KEY,
    task_id    INTEGER NOT NULL REFERENCES tasks(id),
    author_id  INTEGER NOT NULL REFERENCES users(id),
    body       TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE attachments (
    id        SERIAL PRIMARY KEY,
    task_id   INTEGER NOT NULL REFERENCES tasks(id),
    filename  TEXT NOT NULL,            -- name the user gave the file, for display only
    stored_as TEXT NOT NULL UNIQUE      -- random name on disk, chosen by TaskHub
);
