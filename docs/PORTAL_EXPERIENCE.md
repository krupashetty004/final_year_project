# Stage 13 — live portal experience

Validate migration 0012_portal_addresses on a disposable database. No hosted changes have been applied. The live React portal now has section navigation, persistent interface language (English/Kannada/Hindi/Telugu), translated core labels and responsive grids. Translations are initial engineering translations, not independently reviewed; advanced components and server errors remain English.

Customer: save up to ten private addresses from entered coordinates, select before basket generation, inspect order items and filter status. Selecting an address is not checkout approval; existing delivery quote and COD confirmation remain authoritative. Deleting a saved address does not alter past orders.

Merchant: owner creates an unverified store, admin verifies; existing catalogue product can be listed at zero stock under MRP and minimum markup constraints; receive stock via existing batch workflow. Product creation outside existing master catalogue remains admin/seed work. Inventory search and pagination are server-side. Recorded 30-day revenue and estimated gross profit chart includes synthetic labels and accessible data table.

Rider: restore profile, inspect assignment history without past addresses, view a coordinate-only stop schematic after acceptance. Opening an individual OSM map is explicit and discloses location sharing; no automatic external requests, no road geometry/live GPS. Full Leaflet integration remains pending. Admin: authoritative counts, store verification and owner/rider provisioning only. Initial passwords are supplied privately and hashed; never log them, share securely. Password-change/reset workflow remains pending.

Run frontend lint/build/tests, then browser tests across small/large screen, keyboard, locale, sign-in, scoped address CRUD, onboarding, receipt, order details, dispatch/history and authorization. Backend tests/test_portal_extras.py covers pure contracts, not DB isolation. No results claimed until executed.
