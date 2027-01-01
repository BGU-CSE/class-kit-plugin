-- The Home Session Companion's feedback (D-057): one row per like, rating or comment.
CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, received TEXT, course TEXT, unit TEXT, session TEXT, goal TEXT, item TEXT DEFAULT '', kind TEXT, value INTEGER, text TEXT, client TEXT, at TEXT);
-- One like and one rating per browser, question and block: the Worker finds the last one by this index.
CREATE INDEX IF NOT EXISTS feedback_by_browser ON feedback (client, goal, kind);
