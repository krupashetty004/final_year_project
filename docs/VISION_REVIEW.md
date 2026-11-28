# Stage 7: persistent recognition review

Validate 0006_vision_review on a disposable PostgreSQL database, then apply via Alembic (not dashboard SQL). This session does not apply hosted migrations. Keep local vision worker bound to 127.0.0.1. The existing model configuration from MULTIMODAL_VISION.md applies.

In merchant portal select owned store, upload image, optionally retain a sanitized JPEG preview (original not retained), analyze and save. Confirm a non-ambiguous top candidate, correct using actual store SKU and reason, or reject. Final decisions are immutable; duplicate same-decision requests replay. Scan status confirmed means review complete, not inventory counted. Use separate stock receipt/offline-sale controls only with verified physical quantities.

Register independent single-product reference photos with explicit SKU, provenance and permission. The worker computes CLIP fingerprint-compatible vectors; same raw image hash cannot be silently relabeled. Delete reference to remove vector and retained preview. Existing synthetic placeholder images are not valid references. Optional shelf preview withdrawal removes stored pixels and training eligibility; metadata/audit remain. Maximum 100 retained previews and 100 references per store. Only authorized owner/admin can access. Retention beyond demo, quotas for metadata, backup handling and stronger moderation require security review.

The feedback queue shows corrected, rejected and unknown regions; no automatic model updates. Review label quality, provenance, consent and independent train/validation/test splits before using images. Reference matching is incremental retrieval improvement, not model retraining or demonstrated accuracy. Actual model evaluation remains stage 14.

Tests: pytest tests/test_vision_review.py tests/test_live_vision.py plus PostgreSQL fixture coverage for review replay, ownership, concurrent requests, retention withdrawal and reference deletion. No test execution claimed.
