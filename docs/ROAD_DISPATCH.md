# Stage 9: road-network delivery routing

Validate 0008_road_dispatch on disposable PostgreSQL before upgrading hosted DB. Do not apply ad hoc SQL separately from Alembic.

Optional free local OSRM setup: prepare a licensed OpenStreetMap regional extract covering demo store/customer coordinates, record extract date and source/license, run OSRM extract/partition/customize with the driving profile, then osrm-routed --algorithm mld. On Windows, use Docker/WSL if available, keep graph artifacts on D:, and publish only 127.0.0.1:5000. Download/preprocessing must be explicit, not automatic. See https://project-osrm.org/docs/v5.24.0/api/ for HTTP protocol and https://github.com/Project-OSRM/osrm-backend for setup. Set OSRM_BASE_URL=http://127.0.0.1:5000 in private API .env, restart. No public server or API key. OSM attribution: © OpenStreetMap contributors (https://www.openstreetmap.org/copyright).

The admin dispatch endpoint considers active, available, fresh riders with operator-verified weight and no current assignment. Shortlist up to five from up to 30 eligible locked profiles, obtain one directed OSRM table for their origins, all mandatory pickup stores and customer. Solve each single-rider tour with OR-Tools; score travel/wait minutes + two minutes per assignment in last 24 hours. No proof of globally optimal rider selection. Time windows supported in solver, not yet collected from order UI. Null arcs are unreachable; local provider failure falls back to explicit straight-line estimate, not a road result. OSRM distance is sum of matrix legs along selected stop sequence, no full route geometry or live traffic. Demo quote and shopping-stage ETA unchanged.

Rider decline and admin release before first pickup record history, mark old rider unavailable, exclude old rider for that order, then dispatch again explicitly. Post-pickup incident reports never release stock or change physical custody; manual admin resolution required. Rider UI shows estimated stop sequence and fallback reason. Admin can load reports and release before pickup. One active order per rider is retained: cross-order batching is not implemented. Assignment history for pre-0008 deliveries is partial; customer cancellation now closes open assignment history in the same transaction; repeated notification semantics and cancellation audit consistency need integration testing.

GET /api/v1/commerce/delivery/metrics (admin) reports sample counts and mean absolute error between assigned-to-reported-arrival elapsed minutes and estimated route minutes for rows with actual arrival. Not live GPS accuracy or ML performance. No real events collected here.

Run pytest tests/test_road_dispatch.py tests/test_delivery_routing.py; then local OSRM matrix, live database dispatch, concurrency, cancellation, release, and incident flows. No executed results claimed in this session.

Stage 17 part 9: added isolated actual OSRM engine workflow using synthetic OSM-format four-node detour, OR-Tools pickup order and adapter/dispatch verification. Not a real geographic graph. Execution pending; regional extract still operator-provided.

Stage 17 part 11: verified real OSRM on artificial network (46142682049), stored measured report. Regional graph and empirical ETA calibration remain pending.

Stage 17 part 25: optional admin maximum estimated route duration (1–1440 minutes) now passes through assignment into the existing OR-Tools solver and records the limit in route audit. No deadline guarantee, absolute scheduling or batching. 18 pure helper tests passed; live solver/API integration awaits CI.

Part 29: administrator POST /api/v1/commerce/delivery/batch-preview evaluates two distinct prepared orders and a fresh eligible rider, operator-verified loads and separate minute limits. All pickups before both drops, maximum six unique stores, fixed service assumptions. Read-only snapshot may become stale. No actual multi-order assignment; existing constraint retained. 12 helper tests passed; live integration pending.

Part 30: actual two-order assignment is implemented in 0015_delivery_batches but awaits migration/integration CI. Both orders remain individually settled; require both accept before pickup, all pickups before arrival, first settlement before second arrival. Existing single-order dispatch preserved. Hosted upgrade not applied; operator must wait for verified migration before using new branch on hosted.
