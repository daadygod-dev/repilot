# Migrations

Forward-only SQL migrations, one directory per dialect:

```
migrations/
  sqlite/       001_initial.sql, 002_add_lease_indexes.sql
  postgresql/   001_initial.sql, 002_add_lease_indexes.sql
```

## How they run

`Database.migrate()` in `src/ptgen_service/db.py`:

1. Selects `migrations/<dialect>/`.
2. Ensures `schema_migrations(version, applied_at, checksum)`.
3. Skips already-applied versions and verifies their checksums.
4. Splits each file into individual statements (dollar-quote, quote, and comment aware).
5. Executes all pending migrations inside one transaction.
6. Records each version with its SHA-256 checksum.

A failed migration rolls back the whole batch and records nothing. Fix the SQL and re-run.

## Rules

- Never edit an applied migration; add a new one.
- Keep both dialects in sync.
- Constraints are never weakened to accommodate a dialect.
- Existing rows are preserved; no destructive statements without an explicit, reviewed data migration.
- Legacy rows from the Phase 5 runner have a NULL checksum and are accepted; new rows are checksummed.

## Tooling decision

Alembic is the common choice when the application uses SQLAlchemy. This service uses hand-written SQL repositories with two dialects and dialect-specific triggers, so the project uses a purpose-built SQL migration runner. It meets the functional requirements (version ledger, sequential upgrades, checksums, transactional apply, failure recovery) without adding an ORM stack. If the team adopts SQLAlchemy later, these files can be imported into Alembic revisions.
