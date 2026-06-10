# 0019 Database schema versioning and migrations

## Status

Accepted

## Context

CuryCue stores show state in a per-project SQLite file that users carry between
CuryCue versions. Schema changes used to require manual database edits, which
is unacceptable for live-show infrastructure: opening an old project with a
newer CuryCue must either upgrade the database safely or leave it untouched.

## Decision

The schema version is tracked in SQLite `PRAGMA user_version`. The code-side
constant `SCHEMA_VERSION` and the ordered `_MIGRATIONS` list live in
`SRC/CuryCue/MysqlBase.py`.

On every connect (`ConnectDb()`), `ensureDatabaseSchema()` runs before any
other query:

- Database version equals `SCHEMA_VERSION`: no-op.
- Database version is newer than the code: warn loudly (`print` + `ui.status`)
  and leave the file untouched. Execution continues; older code ignores
  columns it does not know.
- Database version is older: first take an online backup via the sqlite3
  backup API to `<dbfile>.before_migrate_v<old>_<timestamp>.db`, then apply
  pending migrations in order inside one transaction, stamp the new
  `user_version`, and commit. Any failure rolls back, keeps the old version
  stamp, and reports loudly.

Rules for migrations:

- Migrations never go through `executeUpdateQuery()`, which swallows
  exceptions. They use a raw cursor so failures surface.
- Each migration is idempotence-guarded (for example, checking
  `PRAGMA table_info` before `ALTER TABLE`), because pre-versioning databases
  may already contain a change while still reporting `user_version 0`.
- `createNewDatabase()` always creates the latest schema and stamps
  `SCHEMA_VERSION` immediately; new databases never run migrations.
- Backup files (`*.before_migrate_*`) are not committed to the repository.

Migration 1: `ALTER TABLE cue ADD COLUMN label_color TEXT NOT NULL DEFAULT ''`.

## Consequences

Old project databases upgrade automatically and reversibly (the backup sits
next to the database file). Future schema changes are one `_MIGRATIONS` entry
plus a `SCHEMA_VERSION` bump. Databases from newer CuryCue builds are not
modified by older builds.
