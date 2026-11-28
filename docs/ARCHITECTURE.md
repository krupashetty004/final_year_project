# Architecture

Current: React/Vite PWA talks to an Express/SQLite preview; a separate FastAPI/PostgreSQL foundation and a vision health scaffold exist. This has not been verified end-to-end. Target: FastAPI/PostgreSQL becomes the transactional source of truth; keep the preview until equivalent contracts pass integration tests. A modular monolith will host agent tools and transactional services; vision inference may remain separate. See PROJECT_SPEC.md for target agent responsibilities and workflows. Database relationships, actual API contracts and model data flow need further audit.
