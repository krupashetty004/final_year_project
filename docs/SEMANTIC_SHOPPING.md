# Stage 8 — semantic product discovery

Apply migration 0007 via Alembic after disposable DB validation. Seed catalogue first. No hosted migration or indexing executed in this session. Lexical search is available without a model; explicit semantic fallback is shown.

Optional local setup in services/api:
- Install requirements-semantic.txt in existing venv on D:.
- Explicitly download a trusted pinned multilingual 384-dimensional sentence-transformers model (candidate: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) to D:/dev-cache/models/multilingual-minilm. Verify upstream license, revision and hashes. Do not assume all four supported languages have equal quality.
- Set TEXT_EMBEDDING_MODEL_DIR=D:/dev-cache/models/multilingual-minilm in private .env, restart backend after model changes.
- Run python -m app.modules.shopping.index_catalogue --apply
- Reindex after catalogue or alias changes. Old model vectors are isolated by fingerprint; stale documents are excluded by source hash. Exact cosine search is appropriate for small academic catalogue; no ANN speed claim.

Customer sets location and optional budget, opens Catalogue cart / Discover nearby products, searches or leaves query empty for recommendations. Lexical and semantic matches are merged via reciprocal rank fusion; only verified stores with available unexpired, unreserved stock and one selling unit within budget are shown. The estimate includes per-store demo delivery. An exact SKU can be manually added to cart; full basket and checkout independently revalidate. No automatic substitution. Opt-in allows repeat-purchase, category and brand ranking; opt-out clears preferences and stops individual history ranking. Aggregate popularity remains available without consent; historical sales are retained for transactions.

Validation: pytest tests/test_semantic_shopping.py and DB-backed consent, stale vector, offer, isolation and budget tests. Human-label relevant product IDs for multilingual queries; measure precision, recall and NDCG with held-out query sets, lexical vs hybrid comparisons, and latency. No fabricated scores. Recipe generation, list extraction, unrestricted language understanding and collaborative filtering still pending.

Stage 17 part 7: explicit pinned acquisition helper, separate model-smoke CI and real encoder/index/discovery validation fixture added. To acquire locally after installing optional dependencies, use python -m app.acquire_semantic_model --output D:/dev-cache/models/multilingual-minilm (new directory only); existing explicit indexing command unchanged. Check Apache-2.0 terms and upstream model revision. Kannada/Telugu are exploratory, not listed explicitly in upstream metadata. No evaluation score until actual CI results.
