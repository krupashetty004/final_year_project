# AI Powered Retail Connect

Agentic AI-powered hyperlocal commerce platform connecting customers with verified Kirana stores, including inventory forecasting and vision, constrained pricing, customer shopping, multilingual assistance and delivery allocation.

**Authoritative runtime:** React/TypeScript Vite PWA, FastAPI, PostgreSQL/Supabase, LangGraph and OR-Tools. The original Express/SQLite preview remains isolated. Start with [Windows deployment and demonstration guide](docs/FINAL_DEMO.md). The corrected deployment CI run (46140607124) passed 107 backend and 5 frontend tests, exact 0003→0013 migration and real tracked synthetic snapshot import. Hosted database is now verified at 0013_security_sessions. Hosted demo seed, local browser/device and optional model validation remain pending.

- [Enhanced project specification](docs/PROJECT_SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Progress and remaining gaps](docs/PROGRESS.md)
- [Implementation state](docs/IMPLEMENTATION_STATE.md)
- [Research evaluation](docs/EVALUATION.md)
- [Security hardening](docs/SECURITY_HARDENING.md)

## Quick start (Windows, from repository root)

```powershell
.\scripts\windows\retail.ps1 -Action Setup
.\scripts\windows\retail.ps1 -Action Check
```

Preserve existing private services/api/.env or create it from services/api/env.local.example. Follow the explicit migration and one-time seed steps in FINAL_DEMO.md. In separate terminals use -Action Api and -Action Web, then open http://127.0.0.1:5173. Optional local models and worker are separate. No paid services required by the core demo. Do not expose loopback services publicly.

## Validation

```powershell
.\scripts\windows\retail.ps1 -Action Validate
```

GitHub Actions runs full isolated PostgreSQL integration tests, including the authenticated order journey. Never point integration tests at the hosted database. No real-world AI accuracy or production readiness is claimed.

Latest deployment checkpoint: hosted schema verified at `0014_order_budget`, CI run 46141337439 passed 114 backend tests, five frontend tests, seeded proactive worker and customer Chromium smoke. Other browser role tests pending; hosted seed and Windows local startup still required.
