# Architecture

The live React/Vite PWA uses FastAPI and PostgreSQL for accounts, listings, inventory, checkout and the four role workspaces. The Express/SQLite preview remains a separate entry point. FastAPI contains the role-scoped workflow and agent modules, and optional vision inference can run separately. The API stores uploaded catalogue photos on local disk and keeps their store and product references in PostgreSQL. See PROJECT_SPEC.md for the objective definitions and IMPLEMENTATION_STATE.md for verification evidence and field limits.
