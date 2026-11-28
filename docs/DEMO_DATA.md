# Synthetic PostgreSQL demo setup

Use the existing tracked SQLite snapshot; do not rerun its destructive file generator against the original snapshot. The hosted database was previously empty, but the importer checks again under locks. It refuses a nonempty target and never resets tables. All records are synthetic. Placeholder image references are not imported; real SKU image data is a separate task.

From services/api with the existing virtual environment and private .env, first validate migrations on a disposable database. Apply the intended Alembic upgrade once verified. Then dry run:

    python -m app.demo_seed

Review counts and demo store coordinates. To import explicitly into an empty target:

    python -m app.demo_seed --apply --rebase

Omit --rebase to preserve original November 2026 snapshot dates. Rebase shifts synthetic dates relative to the current date, not real-world observations. Input IMPORT SYNTHETIC at the confirmation prompt. Enter four distinct private passwords (minimum 12 characters). No password is printed, committed or stored in plaintext. Account emails: demo-owner@example.invalid, demo-customer@example.invalid, demo-delivery_partner@example.invalid and demo-admin@example.invalid. Other source users are disabled to avoid public shared demo credentials. These addresses are intentionally non-deliverable.

The importer uses one transaction, verifies exact row counts and inventory/batch quantity reconciliation, clears simulated holds without backing orders, preserves history IDs and anonymizes contact data. Never use with real customer data. Import failures roll back.

Merchant inventory now supports receiving physical batches and recording offline sales. Confirm the actual quantity and batch details. The service locks stock, rejects stale versions, consumes only unexpired and unreserved batches in FEFO order, records sales, and stores operation IDs for retry deduplication. It does not yet support arbitrary correction, product creation, returns or offline IndexedDB synchronization. See /docs for API contracts.

No import has been executed through the connector; run the dry run and integration tests before relying on it.

Stage 17: use guarded Windows -Action Seed -Rebase after verified head. CI now checks actual tracked SQLite import, stock reconciliation, all four role logins and duplicate import refusal in a separate disposable database. Results pending; no hosted import yet.
