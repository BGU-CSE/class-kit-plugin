-- The Home Session Companion's feedback (D-057): one row per like, rating or comment.
CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, received TEXT, course TEXT, unit TEXT, session TEXT, goal TEXT, kind TEXT, value INTEGER, text TEXT, client TEXT, at TEXT);
