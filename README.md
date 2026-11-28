# AI Powered Retail Connect

Agentic hyperlocal commerce connecting customers with verified Kirana stores. Five specialized agents coordinate inventory/vision/forecasting, constrained pricing, shopping, multilingual intent and delivery.

**Current verified checkpoint:** `7f48d20`, application CI [46149624313](https://github.com/krupashetty004/final_year_project/actions/runs/46149624313): 268 backend tests, five frontend tests, four Chromium roles, seeded integration, waste and offline checks passed. Speech/OCR [46148863596](https://github.com/krupashetty004/final_year_project/actions/runs/46148863596) passed execution checks on generated/printed fixtures. Docker [46149624349](https://github.com/krupashetty004/final_year_project/actions/runs/46149624349) passed full container order journey and restricted-role/port checks at the same verified revision. Hosted schema is verified at `0014_order_budget`; data is empty pending private seed. Read [current handover](docs/FINAL_HANDOVER.md) for limitations and evidence. This is an academic local demo, not production certification.

## Run on Windows

Use Git, Python 3.12, Node 22+ and Bun 1.4.5. Clone/switch to `development/complete-agentic-platform` on D:; preserve local changes and private env files. See [Windows guide](docs/FINAL_DEMO.md).

```powershell
.\scripts\windows\retail.ps1 -Action Setup
.\scripts\windows\retail.ps1 -Action Check
.\scripts\windows\retail.ps1 -Action Seed -Rebase
```

Seed only an empty migrated database, with four distinct privately entered passwords. Skip if already initialized. Start `-Action Api` and `-Action Web` in separate terminals; open http://127.0.0.1:5173. Run `-Action Accept` to check readiness and protected proxy (no login or writes). Never run disposable CI seed or integration fixtures against Supabase. Optional models and worker have separate documented setup.

Alternatively use [local Docker](docs/DOCKER_DEMO.md), which uses a separate local database and http://127.0.0.1:3000. Do not mix the two deployment targets.

## Documentation

- [Final handover and acceptance gates](docs/FINAL_HANDOVER.md)
- [Project specification](docs/PROJECT_SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Progress](docs/PROGRESS.md)
- [Research evaluation](docs/EVALUATION.md)
- [Model registry](docs/MODEL_REGISTRY.md)
- [Security](docs/SECURITY_HARDENING.md)
- [Field-data collection](ml/datasets/collection_templates.md)

The React/Vite PWA, FastAPI, PostgreSQL/Supabase, LangGraph and OR-Tools runtime is authoritative. The original Express/SQLite preview is retained separately. No paid services are required for the core demo. No real payments, independent model accuracy or production-readiness claims.

**Current development migration gate:** new code targets `0015_delivery_batches`, pending CI; hosted remains `0014_order_budget`. Do not run the new release against hosted until the migration is reviewed and applied. Existing Docker data requires an explicit backed-up upgrade; fresh disposable CI is separate.

**Current schema:** hosted and validated application both at 0016_refund_reconciliation; see current FINAL_HANDOVER.md. Do not upgrade a nonempty database automatically.

Current verified baseline: f41d691, [370 backend tests and five frontend tests](https://github.com/krupashetty004/final_year_project/actions/runs/46159731013), [Docker](https://github.com/krupashetty004/final_year_project/actions/runs/46159731166). See FINAL_HANDOVER.md for the authoritative current operator steps.
