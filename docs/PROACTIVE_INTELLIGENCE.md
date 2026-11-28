# Stage 11 — proactive intelligence

Validate 0010_proactive_intelligence on disposable PostgreSQL before applying Alembic to hosted DB. No hosted schema/data edits or worker execution in this session.

From services/api with private .env and activated venv:
    python -m app.agents.proactive_worker
For an explicit continuous local process:
    python -m app.agents.proactive_worker --watch --interval 60 --limit 25

Stop with Ctrl+C. This is not a cloud automation and only runs while the process is alive. No paid scheduler. Prefer this worker instead of running expiry_worker in parallel. Up to 25 inventory listings per default tick, next check in six hours, one hour after failure; new listings prioritized, same inventory locks as checkout and SKIP LOCKED. Worker checks verified stores with active owners, including unlisted inventory. Each item in its own transaction, savepoints isolate analysis failures. Bounded reservation and proposal cleanup and delivery escalations. Persistent run counts reflect actual work only.

Inventory: low stock uses unexpired/unreserved batch sellable quantity, reconciles batch totals and holds against inventory, flags expired and expiring within seven days. Does not change physical stock. Discrepancy blocks automatic recommendations. Uses existing TSB and pricing graph for forecast-based replenishment and constrained proposals; no supplier purchase order or automatic price change. At most one automatic pricing proposal per store/product/day if any price recommendation already exists that day. Acknowledgement is not resolution; daily alerts may recur. Expiry and reorder thresholds are demo choices.

Delivery: waiting prepared dispatch or unaccepted assignment beyond ten minutes, accepted beyond thirty, pickup/arrival inactivity beyond sixty, or partially prepared expired reservation raises review alert. Administrator must verify physical custody and use existing release/dispatch flow; no automatic release or refund. Fully unprepared expired reservations are cancelled by existing service. Expired shopping proposal snapshots are cleared while retaining audit metadata.

Merchant panel shows observed 30-day recorded revenue, estimated gross profit before other costs, synthetic row counts, checked listing count, alerts and explicit price decisions. Admin sees delivery alerts and worker runs. No personal location or raw prompt in worker diagnostics. No automatic learning, profit uplift, stockout reduction or waste reduction claimed.

Validation: pytest tests/test_proactive.py plus disposable PostgreSQL tests of concurrent worker, alert deduplication, same-day pricing, safe expiry, session cleanup, ownership, and real worker execution. Alert precision and recall need labelled scenarios. Current implementation is not production validated.
