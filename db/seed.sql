-- Demo data: two customer teams on the hosted service
-- accounts and passwords live in Keycloak (keycloak/realm-taskhub.json)
INSERT INTO users (email, name) VALUES
 ('alice@nordlicht.example', 'Alice Admin'),
 ('bob@nordlicht.example',   'Bob Berg'),
 ('carol@nordlicht.example', 'Carol Chen'),
 ('dave@acme.example',       'Dave Dorn');
INSERT INTO projects (name, owner_id) VALUES ('Website relaunch', 2), ('Acme payroll migration', 4);
INSERT INTO project_members VALUES (1, 2), (1, 3), (2, 4);
INSERT INTO tasks (project_id, title, description, assignee_id, due) VALUES
 (1, 'Design new start page', 'Mock-ups for desktop and mobile', 3, '2027-01-15'),
 (1, 'Migrate blog posts', 'About 400 posts from the old CMS', 2, '2027-01-31'),
 (2, 'Export salary data', 'Use the HR export: server hr-db01, user payroll, password Payr0ll-2026', 4, '2027-01-10'),
 (2, 'Check tax tables 2027', '', 4, '2027-01-20');
INSERT INTO comments (task_id, author_id, body) VALUES
 (1, 3, 'First draft is in the shared folder.'),
 (3, 4, 'Export done, file attached.');
