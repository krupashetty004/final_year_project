# Decisions

- Preserve existing code and make FastAPI/PostgreSQL the target authoritative backend, per project specification.
- Use Alembic as schema migration authority for new databases, avoiding simultaneous PostgreSQL entrypoint initialization. Existing data volumes require a safe migration strategy; no volume has been removed.
- Work on D: as requested, avoiding large artifacts on C:.
