-- A table made before blocks were rated (2026-12-20) gains the `item` column. Run on every deployment;
-- on a table that has it, SQLite answers "duplicate column name", which the deployment expects.
ALTER TABLE feedback ADD COLUMN item TEXT DEFAULT '';
