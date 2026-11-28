# Decisions

- Preserve existing code and make FastAPI/PostgreSQL the target authoritative backend, per project specification.
- Use Alembic as schema migration authority for new databases, avoiding simultaneous PostgreSQL entrypoint initialization. Existing data volumes require a safe migration strategy; no volume has been removed.
- Work on D: as requested, avoiding large artifacts on C:.

- Delivery/COD: retain original reservation checkout, require a separate customer-confirmed delivery quote, operator-verified load and active rider. Cash report followed by customer receipt confirmation is a demo acknowledgment, not payment-gateway verification. Reserve until completion, forbid customer cancellation after first pickup, and commit batch consumption and sales atomically. Road routing and exceptions require subsequent work. Keep Alembic as sole schema authority.
