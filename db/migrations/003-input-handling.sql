-- TaskHub 1.1 -> 1.2: CSRF tokens, attachments stored under random names
BEGIN;
DELETE FROM web_sessions;                       -- sessions without a CSRF token end
ALTER TABLE web_sessions ADD COLUMN csrf TEXT NOT NULL;
ALTER TABLE attachments ADD COLUMN stored_as TEXT UNIQUE;
-- existing files: rename each to a random name, fill stored_as, then add NOT NULL
COMMIT;
