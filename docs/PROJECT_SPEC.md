# AI POWERED RETAIL CONNECT — FINAL ENHANCED IMPLEMENTATION

## 1. Resume existing implementation

Act as a senior full-stack engineer, AI/ML engineer and agentic AI architect responsible for completing this final-year engineering project.

Repository: https://github.com/krupashetty004/final_year_project

Local workspace: D:\final_year_project

Branch: development/complete-agentic-platform

The repository is already cloned. Previous implementation exists and must be reused.

The previous session:

- Saved the complete implementation brief and persistent project context.
- Corrected the Alembic schema path.
- Removed duplicate PostgreSQL initialization.
- Could not execute frontend tests because dependencies were missing.
- Could not execute backend tests because SQLAlchemy was missing.
- Has not verified migrations against PostgreSQL.
- Left uncommitted changes.

Do not clone again, restart the project or overwrite existing work.

Do not search for or request project-understanding.pdf. The original 72-page PDF is intentionally excluded to reduce context consumption.

This prompt and the existing repository documentation provide the required project context. Where requirements conflict, this prompt takes priority.

Read AGENTS.md, docs/IMPLEMENTATION_STATE.md and docs/TASKS.md first. Read other project documentation selectively when required.

## 2. Complete project understanding

Project title: AI Powered Retail Connect.

The project is an intelligent, agentic AI-powered hyperlocal commerce platform connecting customers, local Kirana stores and delivery partners.

Traditional Kirana stores face inaccurate inventory, manual stock management, poor demand forecasting, product expiry, inefficient pricing, limited digital accessibility and difficulty competing with large quick-commerce platforms.

Customers face inaccurate stock visibility, difficulty comparing nearby stores, high delivery costs, language barriers and limited intelligent shopping assistance.

Our solution uses existing local retail infrastructure instead of requiring dedicated warehouses or dark stores.

The platform consists of five specialized AI agents and a central multi-agent coordinator.

Original objectives:

- O1: Inventory recognition, monitoring and predictive replenishment.
- O2: Intelligent dynamic pricing.
- O3: Personalized customer shopping assistance.
- O4: Multilingual and rural-language shopping accessibility.
- O5: Intelligent delivery allocation.
- O6: Unified integration of all five agents.

Implement the enhanced version of these objectives, not the earlier basic implementation.

The main research contribution is constraint-aware, multimodal, self-correcting multi-agent orchestration for intelligent hyperlocal commerce.

Do not claim that existing algorithms are newly invented.

## 3. Mandatory constraints

- Target zero additional software and infrastructure expenditure.
- Use free and open-source libraries and appropriately licensed models and datasets.
- Do not use paid APIs, paid datasets, paid hosting or paid training.
- Do not enable billing or create paid subscriptions.
- Free-tier services must remain optional.
- Support local demonstration without mandatory cloud services.
- Use existing hardware, local CPU/GPU, Google Colab free or Kaggle free compute where available.
- Verify model availability, dataset licences and external service restrictions.
- Do not assume free API quotas are unlimited.
- Do not fabricate datasets, model weights, experimental results or test outcomes.
- Preserve existing working code.
- Do not push changes remotely without authorization.

Store project-related dependencies, virtual environments, caches, datasets, temporary files and model artifacts on D: wherever configurable.

## 4. Credit-efficient execution

My remaining Codex allowance is limited.

Therefore:

- Do not repeat the complete repository audit.
- Do not repeatedly read unchanged files.
- Do not regenerate existing documentation.
- Do not produce lengthy explanations before implementation.
- Do not rewrite working frontend components unnecessarily.
- Do not introduce redundant frameworks.
- Avoid unnecessary subagents and duplicated work.
- Make targeted changes.
- Batch related implementation tasks.
- Use lightweight development datasets.
- Use pretrained models and transfer learning where appropriate.
- Run targeted tests after changes and broader tests at milestones.
- Install heavyweight dependencies only when required.
- Avoid unnecessary LLM calls.
- Use deterministic algorithms for calculations and transactional operations.
- Cache expensive model inference where appropriate.
- Maintain resumable checkpoints.
- Continue automatically unless a genuine blocker requires user intervention.

Do not claim that the complete project is guaranteed to fit within the remaining allowance.

## 5. Final technology stack

Reuse the existing architecture wherever practical.

Frontend:

- React 19.
- TypeScript.
- Vite.
- Tailwind CSS.
- React Router.
- TanStack Query.
- Existing multilingual PWA foundation.
- IndexedDB and Service Workers for offline functionality.

Backend:

- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy.
- Alembic.
- REST APIs.
- Background processing where required.

Database:

- PostgreSQL.
- pgvector.
- PostGIS.
- Optional Supabase free tier.

Agentic AI:

- LangGraph.
- Structured tool calling.
- Configurable Gemini or Groq free-tier provider where available.
- Optional Ollama local inference.
- Deterministic fallbacks.

Computer vision:

- YOLO11 or compatible lightweight detector.
- OpenCV.
- DINOv2 or CLIP.
- PaddleOCR or EasyOCR.
- Barcode recognition.

Machine learning:

- Scikit-learn.
- LightGBM or XGBoost.
- PyTorch where necessary.
- Statistical forecasting.
- SHAP where applicable.
- Joblib.

Optimization:

- Google OR-Tools.
- SciPy.

Speech:

- Whisper or Faster-Whisper.
- Appropriate Indic ASR models where beneficial.
- Silero VAD.
- Regional-language TTS.

Maps:

- OpenStreetMap.
- Leaflet.
- OSRM or suitable local routing alternatives.

Infrastructure:

- Docker Compose.
- GitHub Actions.
- Pytest.
- Vitest.
- Playwright.
- Optional lightweight experiment tracking.

Avoid installing multiple alternatives when one suitable implementation is sufficient.

## 6. Resolve current blockers first

Check the current Git status and preserve uncommitted changes.

Configure development environments and caches on D:.

Suggested locations:

- D:\final_year_project\.venv
- D:\final_year_project\node_modules
- D:\dev-cache\npm
- D:\dev-cache\pip
- D:\dev-cache\huggingface
- D:\dev-cache\torch
- D:\dev-cache\models
- D:\dev-cache\temp

Install dependencies using existing lockfiles and requirements.

Run:

- Frontend lint.
- Frontend tests.
- Frontend production build.
- Backend tests.
- Docker configuration validation.
- PostgreSQL initialization.
- Alembic migrations against a disposable database.

Verify the previously corrected migration path.

Fix actual errors.

Complete only the remaining relevant repository audit.

Do not stop after environment setup. Continue with implementation.

## 7. Backend and database foundation

The existing repository contains an Express/SQLite preview backend and a FastAPI/PostgreSQL foundation.

Make FastAPI and PostgreSQL the authoritative transactional backend.

Gradually migrate existing working Express functionality while preserving frontend API compatibility.

Do not remove the old backend until equivalent functionality is verified.

Reuse existing database tables and extend them through migrations.

Support:

- Users and roles.
- Stores and store verification.
- Customer addresses.
- Products and product variants.
- Product aliases and translations.
- Product images and embeddings.
- Store inventory.
- Inventory batches.
- Inventory events.
- Suppliers.
- Sales history.
- Stock reservations.
- Carts.
- Orders and order items.
- Multi-store fulfillment.
- Payment states.
- Delivery partners.
- Delivery assignments and routes.
- Demand forecasts.
- Reorder recommendations.
- Pricing recommendations.
- Price history.
- Competitor prices.
- Product feedback.
- Agent executions and tool calls.
- Notifications.
- Audit logs.
- Model versions.

Implement:

- Atomic stock reservation.
- Reservation expiration.
- Stock release.
- Concurrent order protection.
- FEFO inventory handling.
- Expiry validation.
- Inventory event history.
- Idempotency.
- Price snapshots.
- Transactional order creation.

Preserve existing useful constraints including integer paise, decimal quantities, explicit units, UUIDs, nonnegative stock and MRP restrictions.

Fix authentication using secure password hashing and maintained JWT libraries.

Enforce role-based authorization and ownership validation.

Remove insecure production defaults.

## 8. Data collection and dataset engineering

Complete actual data engineering, not just documentation.

Reuse the existing deterministic synthetic data generator.

It is intended to provide approximately 20 stores, 800 products, 50 customers, 10 delivery partners and more than 30,000 sales records. Verify actual counts.

Extend synthetic data to include:

- Seasonal demand.
- Festival effects.
- Product expiry.
- Stockouts.
- Price variation.
- Supplier lead times.
- Customer preferences.
- Shopping baskets.
- Delivery scenarios.
- Geographic distribution.

Identify suitable public datasets, including where appropriate:

Computer vision:

- SKU-110K.
- Grocery Store Dataset.
- RPC.
- Open Food Facts.

Demand forecasting:

- M5 Forecasting.
- Corporación Favorita.
- Existing synthetic retail sales.

Recommendations:

- Instacart or suitable publicly accessible retail interaction data.

Speech:

- AI4Bharat datasets.
- Common Voice.
- Suitable Indic and code-mixed speech datasets.

Delivery:

- OpenStreetMap road networks.
- Solomon VRPTW benchmarks.
- Synthetic delivery scenarios.

These are candidate datasets, not guaranteed accessible or suitable sources.

For each selected dataset:

- Verify source and licence.
- Record download requirements.
- Record size and format.
- Implement acquisition scripts.
- Implement preprocessing.
- Validate data quality.
- Create reproducible splits.
- Document limitations.

Do not automatically download every large dataset.

Provide small development subsets where permitted.

Create local Kirana data collection templates for product images, shelf images, SKU metadata, sales, inventory, voice recordings and delivery observations.

Obtain consent for real store or personal data.

Do not fabricate real-world data.

## 9. Agent 1 — Enhanced Inventory Agent

Implement three integrated capabilities.

### A. Multimodal product recognition

Pipeline:

Image upload → preprocessing → object detection → product crops → OCR/barcode/visual embeddings → catalogue retrieval → confidence fusion → SKU matching → merchant verification → inventory update.

Implement:

- Actual detector inference.
- Product crop extraction.
- OCR.
- Barcode extraction.
- Visual embedding generation.
- pgvector similarity search.
- Product alias matching.
- Confidence fusion.
- Unknown product rejection.
- Top-K candidate matching.
- Merchant confirmation.
- Active-learning correction queue.
- Reference image management.

Use pretrained detection models and fine-tune lightweight models where suitable data and compute exist.

Do not confuse generic product detection with exact SKU recognition.

Do not treat visible shelf counts as complete physical inventory.

Require merchant verification for uncertain changes.

### B. Demand forecasting

Implement and compare:

- Seasonal naive.
- Moving average.
- Croston or TSB.
- LightGBM or XGBoost.

Features:

- Sales history.
- Lagged demand.
- Rolling averages.
- Weekday.
- Seasonality.
- Festivals.
- Price.
- Promotions.
- Stock availability.
- Product category.
- Store characteristics.

Handle sparse demand, cold-start products, missing values and stockout-censored sales.

Use chronological validation and prevent leakage.

Generate 7-, 14- and 30-day forecasts.

### C. Replenishment

Implement:

- Safety stock.
- Reorder points.
- Supplier lead-time adjustment.
- Forecast-based replenishment.
- Supplier pack-size constraints.
- Stockout risk.
- Expiry risk.
- Inventory reliability score.

Generate explainable reorder recommendations.

Evaluation:

- Detection mAP50 and mAP50-95.
- Precision and recall.
- SKU top-1 and top-5 accuracy.
- Unknown-product rejection.
- Visible-count error.
- Forecast MAE, RMSE, WAPE and MASE where applicable.
- Inference latency.

## 10. Agent 2 — Enhanced Smart Pricing Agent

Implement intelligent, constrained and explainable pricing.

Inputs:

- Cost price.
- Current selling price.
- MRP.
- Forecast demand.
- Available stock.
- Sales velocity.
- Competitor prices.
- Stock age.
- Expiry proximity.
- Merchant preferences.

Implement:

- Rule-based baseline.
- Demand estimation.
- Learned price-response modelling where data permits.
- Constrained profit optimization.
- Expiry-aware markdowns.
- Predictive waste reduction.
- Explainable recommendations.
- Merchant approval.
- Price history.

Constraints:

- Never exceed applicable MRP.
- Respect configurable minimum margin or markup.
- Respect maximum daily price changes.
- Prevent discriminatory personalized pricing.
- Prevent expired product sales.
- Require approval for exceptional clearance pricing.
- Preserve price stability.

Use SHAP or suitable feature explanations for learned models.

Do not claim causal price elasticity from insufficient data.

Evaluate fixed pricing, rule-based pricing and learned constrained pricing.

Measure profit, revenue, sell-through, waste, price stability and constraint violations.

Implement reinforcement learning or contextual-bandit pricing only as an optional offline simulation after the core pricing system works.

## 11. Agent 3 — Enhanced Customer Shopping Agent

Implement a grounded intelligent shopping assistant.

Capabilities:

- Natural-language shopping.
- Product discovery.
- Nearby store search.
- Semantic catalogue search.
- Personalized recommendations.
- Product and store comparison.
- Budget-aware shopping.
- Shopping list generation.
- Multi-store basket optimization.
- Product substitution.
- Recipe-based shopping lists.
- Repeat purchase suggestions.
- Handwritten shopping list extraction where feasible.

Use hybrid retrieval:

- PostgreSQL structured queries.
- Full-text search.
- Product aliases.
- Semantic embeddings.
- pgvector.
- Geographic filtering.

All product prices, stock, locations and delivery information must come from verified backend tools.

Never invent transactional information.

Recommendation modelling:

- Popularity baseline.
- Content-based ranking.
- Preference-aware recommendations.
- Hybrid or collaborative filtering where sufficient data exists.

Implement actual OR-Tools basket optimization.

Optimize:

- Total product cost.
- Delivery charges.
- Stock availability.
- Store distance.
- Number of stores.
- Estimated delivery time.
- Customer budget.
- Preferences.

Provide cheapest, fastest, single-store and balanced shopping options.

Require customer approval for substitutions and material price changes.

Revalidate stock and prices before checkout.

Evaluate Precision@K, Recall@K, NDCG, retrieval accuracy, basket cost, fulfillment rate, constraint satisfaction and optimization latency.

Compare against nearest-store and greedy shopping baselines.

## 12. Agent 4 — Enhanced Rural Language Agent

Support:

- English.
- Kannada.
- Hindi.
- Telugu.
- Code-mixed speech and text.
- Regional product names.
- Transliteration.

Pipeline:

Voice input → audio preprocessing → speech recognition → language identification → structured intent extraction → regional alias resolution → Shopping Agent → localized response → optional speech output.

Use a suitable lightweight Whisper or Indic ASR implementation.

Implement structured extraction for:

- Product names.
- Quantities.
- Units.
- Budget.
- Brand preferences.
- Language.
- Shopping intent.

Example:

“Eradu kg rice matte one litre oil beku.”

Expected structured output: rice, 2 kg; oil, 1 litre.

Support merchant voice commands for:

- Adding stock.
- Updating inventory.
- Checking stock.
- Reviewing reorder suggestions.

Require confirmation before consequential inventory updates.

Implement multilingual frontend content and accessible interaction.

Evaluate:

- WER.
- CER.
- Intent accuracy.
- Product entity F1.
- Quantity accuracy.
- Unit accuracy.
- Code-mixed request success.
- Latency.

Use actual recorded or licensed speech samples for speech evaluation. Do not claim text-only tests validate speech recognition.

## 13. Agent 5 — Enhanced Delivery Allocation Agent

Implement:

- Eligible partner discovery.
- Availability tracking.
- Nearest-partner baseline.
- Multi-factor assignment.
- Road-network route optimization.
- Multi-store pickups.
- Delivery batching.
- ETA estimation.
- Reassignment after rejection or failure.

Consider:

- Rider distance.
- Store locations.
- Customer location.
- Rider workload.
- Vehicle capacity.
- Order size.
- Pickup constraints.
- Delivery time windows.

Use PostGIS, OSRM and OR-Tools where appropriate.

Implement an ETA baseline and train LightGBM or XGBoost where suitable delivery data exists.

Distinguish real road-network routes from straight-line estimates and simulated routes.

Support delivery acceptance, pickup, in-transit status, completion and cancellation.

Evaluate route distance, assignment latency, workload balance, on-time rate, ETA error and reassignment success.

Compare with nearest-partner and simple routing baselines.

Optional RL delivery experiments must remain isolated simulations.

## 14. Central multi-agent coordinator

Implement real agentic orchestration using LangGraph.

Do not implement five independent chatbots.

Create typed shared state and validated tool contracts early.

Coordinator responsibilities:

- Intent recognition.
- Task decomposition.
- Agent routing.
- Shared state.
- Tool execution.
- Conditional workflows.
- Dependency handling.
- Human approval.
- Error recovery.
- Bounded replanning.
- Execution tracing.

Agents must invoke actual backend and model services.

Example workflow:

1. Customer requests groceries in Kannada.
2. Rural Language Agent transcribes and extracts requirements.
3. Customer Shopping Agent retrieves nearby stores and products.
4. Inventory Agent verifies availability.
5. Current approved prices are retrieved.
6. Basket optimizer generates shopping alternatives.
7. Delivery Agent estimates fulfillment cost and time.
8. Customer receives grounded localized options.
9. Customer confirms the basket.
10. Backend revalidates stock and prices.
11. Inventory is atomically reserved.
12. Order is created.
13. Sandbox payment or COD workflow is completed.
14. Delivery partner is assigned.
15. Merchant prepares the order.
16. Rider completes delivery.
17. Agent execution and transaction history are recorded.

Implement self-correction:

- Out-of-stock → refresh inventory and reoptimize.
- Unavailable store → find alternatives.
- Rider rejection → reassign and reroute.
- Invalid AI output → validate and retry within limits.
- Provider failure → deterministic fallback.
- Ambiguous request → request clarification.

Implement proactive workflows:

- Low stock.
- Reorder recommendations.
- Expiry alerts.
- Inventory discrepancies.
- Pricing recommendations.
- Delivery reassignment.

Implement permissions, bounded retries, timeouts, idempotency, prompt injection protection and approval checkpoints.

LLMs must never directly execute arbitrary SQL or bypass transactional business rules.

## 15. Complete frontend

Extend the existing React PWA rather than rebuilding it.

Merchant portal:

- Dashboard.
- Store profile.
- Product catalogue.
- Inventory management.
- Shelf image upload.
- Detection review.
- Reference image management.
- Demand forecasts.
- Reorder suggestions.
- Expiry alerts.
- Pricing approvals.
- Voice inventory.
- Sales analytics.
- Order fulfillment.
- Agent execution history.

Customer portal:

- Authentication.
- Location and address.
- Nearby verified stores.
- Product search.
- AI shopping assistant.
- Voice shopping.
- Multilingual interface.
- Optimized shopping baskets.
- Cart.
- Checkout.
- Order tracking.
- Order history.
- Preferences and feedback.

Delivery portal:

- Availability.
- Assigned orders.
- Pickup details.
- Route information.
- Accept/reject assignment.
- Delivery status.
- Delivery history.

Admin portal:

- User management.
- Store verification.
- Catalogue moderation.
- Delivery partner management.
- Agent monitoring.
- Model metrics.
- System health.
- Audit logs.

Implement responsive layouts, loading states, error states and accessible interfaces.

Replace placeholders with actual backend-connected functionality.

Implement offline catalogue caching and safe synchronization of supported operations.

Do not claim offline data represents current live inventory.

## 16. Complete commerce workflows

Implement:

- Registration and authentication.
- Store verification.
- Product management.
- Inventory management.
- Cart validation.
- Atomic reservations.
- Multi-store orders.
- COD and clearly labelled sandbox payments.
- Merchant fulfillment.
- Delivery assignment.
- Order tracking.
- Cancellation.
- Reservation release.
- Refund states.
- Sales and inventory updates.

Use secure transactional operations.

Do not perform real payments.

## 17. Complete AI/ML lifecycle

This is a mandatory deliverable.

For every applicable learned model, implement:

1. Dataset acquisition.
2. Data validation.
3. Preprocessing.
4. Feature engineering.
5. Baseline modelling.
6. Model selection.
7. Training or justified pretrained inference.
8. Validation.
9. Testing.
10. Artifact serialization.
11. Model registry.
12. Inference integration.
13. Evaluation.
14. Error analysis.
15. Reproducibility.

Use the existing ml/ directory and vision service.

Provide:

- Training scripts.
- Inference scripts.
- Evaluation scripts.
- Configuration files.
- Reproducible random seeds.
- Dataset manifests.
- Model cards.
- Machine-readable metrics.
- CPU development configurations.
- Optional GPU configurations.

Actually train lightweight forecasting, recommendation, pricing and ETA models where sufficient suitable data exists.

Run real pretrained vision and speech inference.

For expensive vision fine-tuning or GPU training:

- Prepare Google Colab/Kaggle-compatible scripts.
- Provide exact execution commands.
- Run a lightweight smoke test where possible.
- Support importing trained artifacts into the application.
- Clearly document pending full training.

Do not mark a model as trained merely because a script exists.

Do not invent evaluation metrics.

## 18. Research evaluation

Compare enhanced methods against simpler baselines.

Required experiments:

- Visual-only versus multimodal SKU matching.
- Statistical versus learned forecasting.
- Fixed versus rule-based versus learned pricing.
- Popularity versus personalized recommendation.
- Greedy versus optimized shopping baskets.
- Standard versus regional alias-assisted language understanding.
- Nearest-partner versus optimized delivery.
- Static sequential workflow versus conditional multi-agent orchestration.
- Agent workflows with and without self-correction.

Measure appropriate model metrics and system-level metrics:

- Task success.
- Tool execution accuracy.
- Grounded response accuracy.
- Recovery success.
- Latency.
- Constraint violations.
- API usage.
- Model inference performance.

Store actual results.

Clearly distinguish synthetic, public benchmark, real-world and simulated evaluation.

Generate reproducible comparison tables and charts.

## 19. Advanced enhancements

Implement after the core workflows are functional:

- Active-learning improvements.
- Predictive household shopping.
- Merchant AI business advisor.
- Collaborative store fulfillment.
- Handwritten shopping lists.
- Improved offline synchronization.
- Inventory reliability scoring.
- Advanced waste reduction.

Optional research extensions after core completion:

- Retail digital twin using SimPy.
- Pricing RL using Gymnasium and Stable-Baselines3.
- Delivery RL simulation.
- Federated learning feasibility experiments.

Do not let optional research extensions delay the complete working core platform.

## 20. Security and reliability

Implement and verify:

- Secure authentication.
- Role-based authorization.
- Store ownership isolation.
- Input validation.
- Secure file uploads.
- Secret management.
- Rate limiting.
- Transaction safety.
- Concurrent stock protection.
- Idempotent operations.
- Agent permission checks.
- Prompt injection protection.
- Validated LLM outputs.
- Audit logs.
- Appropriate personal data protection.

## 21. Testing and deployment

Use existing tests and add missing coverage.

Validate:

- Authentication and authorization.
- Database migrations.
- Inventory constraints.
- Concurrent stock reservations.
- Vision inference.
- Forecasting.
- Pricing constraints.
- Price approval.
- Basket optimization.
- Multilingual intent extraction.
- Delivery assignment.
- Agent routing.
- Failure recovery.
- Checkout.
- Duplicate request handling.
- End-to-end order fulfillment.

Provide a reproducible local Docker deployment.

Maintain README, environment examples, API documentation, architecture diagrams, model documentation and troubleshooting instructions.

The core platform must be demonstrable locally without paid services.

## 22. Execution priority

Execute in dependency-aware order:

P0:

- Resolve current environment blockers.
- Verify PostgreSQL migrations.
- Secure backend foundation.
- Consolidate backend architecture.
- Establish transactional inventory.
- Establish shared agent contracts.

P1:

- Data collection and preprocessing.
- Actual AI/ML modelling.
- Training and inference.
- Inventory Agent.
- Smart Pricing Agent.
- Customer Shopping Agent.
- Rural Language Agent.
- Delivery Allocation Agent.

P2:

- Central multi-agent orchestration.
- Agent collaboration.
- Proactive workflows.
- Self-correction.
- Customer, merchant, delivery and admin interfaces.
- Complete commerce integration.

P3:

- Evaluation.
- Security.
- Testing.
- Deployment.
- Documentation.

P4:

- Remaining advanced enhancements.
- Optional research experiments.

Implement a minimal working vertical slice early, then expand functionality without breaking existing workflows.

## 23. Persistent context and checkpoints

Maintain existing:

- AGENTS.md
- docs/PROJECT_SPEC.md
- docs/ARCHITECTURE.md
- docs/IMPLEMENTATION_STATE.md
- docs/TASKS.md
- docs/DECISIONS.md
- docs/MODEL_REGISTRY.md
- docs/EVALUATION.md

Create missing files only when needed.

Update the existing project specification with the enhanced requirements in this prompt.

Do not duplicate the complete specification across multiple files.

Record:

- Completed tasks.
- Actual tests.
- Failed tests.
- Dataset status.
- Model training status.
- Model artifacts.
- Known limitations.
- Blockers.
- Next task.

Maintain clean local Git checkpoints.

Do not push remotely.

Keep progress reports concise.

## 24. Definition of done

The core project is complete only when:

- All six academic objectives are addressed.
- All five agents execute actual specialized operations.
- Central orchestration performs integrated workflows.
- Actual models and algorithms produce real outputs.
- Model inference is connected to application functionality.
- Shopping answers are grounded in verified data.
- Inventory and orders are transactionally consistent.
- Pricing respects constraints.
- Multilingual shopping functions.
- Delivery assignment and routing function.
- All four user interfaces work.
- Relevant automated tests pass.
- Evaluation is reproducible.
- Deployment instructions work.
- Remaining limitations are documented.

Placeholder endpoints, simulated model outputs presented as real, empty dashboards and unexecuted training scripts do not constitute completion.

## 25. Final execution instruction

Begin immediately from the current repository checkpoint.

Do not ask for the original PDF.

Do not repeat the initial planning process.

Resolve dependency and migration blockers.

Continue implementing the enhanced AI Powered Retail Connect platform using free resources.

Prioritize actual data engineering, AI/ML modelling, agent development and end-to-end integration.

Do not stop after producing another plan or completing a small milestone.

Continue until the core implementation is complete or a genuine external blocker prevents further progress.

Use remaining Codex credits carefully and maintain sufficient checkpoints for future continuation.