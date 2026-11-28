# Current acceptance matrix — Stage 17 part 14

Authoritative requirements: PROJECT_SPEC.md §§18–24. This checkpoint is not a declaration of production readiness or 100% completion.

| Gate | Current evidence | Remaining |
|---|---|---|
| Foundation/auth/transaction safety | 46143489546, 119 backend tests, migration head 0014; hosted RLS check in part 6 | Hosted private seed and fresh runtime preflight; production least privilege and extension advisories |
| Core commerce and collaborative fulfillment | Actual isolated PostgreSQL authenticated single- and two-store order journeys, idempotency and concurrency | Post-pickup incidents/manual recovery, physical delivery validation |
| Four portals and offline | 4/4 Chromium, real IndexedDB receipt and mounted customer catalogue cache | Windows runtime, physical mobile, full localization, offline cold-start/conflict resolution |
| Forecasting and pricing | Live statistical selection, synthetic LightGBM and price constraint tests | Independent sales/stockout history; paired synthetic policy experiment newly added; learned model not promoted |
| Shopping and personalization | Actual MiniLM/pgvector hybrid retrieval, confirmed exact-SKU basket and budget | Independent query labels; chronological synthetic recommendation comparison newly added |
| Speech | Actual Tiny/Small inference, explicit transcript review; both 20% intent on generated fixture | Adequate multilingual human-speech accuracy, independent consented recordings |
| Inventory vision | Actual Tesseract, YOLO/CLIP inference, controlled fusion comparison, review workflow | Independent shelf SKU labels, detector training/validation, handwritten list accuracy |
| Delivery | Actual OSRM artificial graph, OR-Tools, authenticated pickup/COD | Regional OSM graph, measured ETA, safe cross-order batching |
| Coordinator and business advisor | Actual conditional graph, transactional recovery, seeded read-only advisor and proactive worker | Local Ollama inference; independent operational outcomes |
| Deployment | CI Linux, hosted schema 0014, documented D: scripts | Windows setup/health, private seeded hosted demo, Docker compose end-to-end verification |
| Research | Stored actual fixture reports, chronological synthetic forecast experiments, controlled agent and fusion | Independent datasets, robust pricing/recommendation/nearest-partner and regional language comparisons |

Do not mark unmet gates as complete, use synthetic metrics as independent accuracy, or initialize hosted data with public passwords. Optional RL, digital twin and federated research must not delay mandatory demo. Current Docker compose and legacy preview are not equivalent to the verified live Vite/FastAPI workflow; repair and test Docker separately. Next: verify policy report, address deployment readiness and remaining evaluations, then explicitly hand off only genuine local/field-data blockers.
