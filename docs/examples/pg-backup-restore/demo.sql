CREATE TABLE IF NOT EXISTS demo_tasks (
    id integer PRIMARY KEY,
    title text NOT NULL,
    owner text NOT NULL
);

INSERT INTO demo_tasks (id, title, owner)
VALUES
    (101, 'Replace expired certificate', 'Ada'),
    (102, 'Review deployment window', 'Lin')
ON CONFLICT (id) DO UPDATE
SET title = EXCLUDED.title,
    owner = EXCLUDED.owner;
