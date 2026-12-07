# P4b implementation report

## Summary

Implemented and verified Lexidia P4b: fast vector-backed lexical association mapping (`services/wordmap/`) combining WordNet synonyms/antonyms/hypernyms/hyponyms, learner context/chat co-occurrence, and L2-normalized `float32` NumPy matrix dot-product cosine similarity (`data/cache/word_vectors.npz` over deck + top 15,000 dictionary words from `en_core_web_md`), bounded by `WORDMAP_MAX_NODES=60`, cached in an `(lemma, depth, max_nodes)` LRU cache while hydrating live deck status & mastery from SQLite, `GET /api/wordmap/{lemma}`, `scripts/fetch_vendor_assets.py` vendoring pinned Cytoscape.js UMD `3.30.2` (`frontend/static/vendor/cytoscape.min.js`), `components/graphView.js`, `/wordmap` explorer UI, and the Word Modal v4 `"Related"` tab (compact depth-1, max 20 nodes).

`python scripts/check_gate.py --phase P4b` passed with 0 static violations, Ruff clean across 187 files, and **138 passed** tests. `python scripts/smoke_test.py --phase P4b` verified `/api/wordmap/{lemma}`, depth 1/2 limits, vendored Cytoscape serving, `/wordmap` page, and future-route 404s.

## New/changed files

- **Schemas, services, routes:** `backend/app/core/constants.py`, `backend/app/schemas/wordmap.py`, `backend/app/services/wordmap/{__init__,vectors,relations,service}.py`, `backend/app/api/routes/wordmap.py`, `backend/app/web/pages.py`, `backend/app/main.py`.
- **Vendored asset & gate:** `scripts/fetch_vendor_assets.py`, `frontend/static/vendor/cytoscape.min.js`, `scripts/gate_checks.py`.
- **Frontend:** `frontend/templates/layouts/base.html`, `frontend/templates/pages/wordmap.html`, `frontend/templates/partials/word_modal.html`, `frontend/static/css/pages/wordmap.css`, `frontend/static/css/components/modal.css`, `frontend/static/js/components/{graphView,wordModal}.js`, `frontend/static/js/pages/wordmap.js`.
- **Tests & smoke:** `tests/unit/{test_wordmap,test_frontend_sources}.py`, `tests/integration/{test_p4b_wordmap_api,test_health,test_pages,test_words_review_api}.py`, `scripts/smoke_test.py`.
- **Docs:** `docs/{API,DECISIONS,PROGRESS}.md`, `docs/reports/P4b.md`.

## Real verification output

Command: `python scripts/check_gate.py --phase P4b`

```text
Static gate: 0 violation(s)
All checks passed!
187 files already formatted
138 passed, 1 warning in 40.50s
Gate P4b: PASS
```

Command: `python scripts/smoke_test.py --phase P4b`

```text
{"llm_provider": "mock", "spacy_model_loaded": true, "status": "ok", "version": "0.1.0"}
P4b vector-backed Word Map, Cytoscape vendor asset, and future 404s verified
Smoke P4b: PASS
```

Command: `python scripts/fetch_vendor_assets.py`

```text
Vendored cytoscape@3.30.2 -> frontend\static\vendor\cytoscape.min.js (373304 bytes, sha256=83e8c54a6bec655bfd81df07df605649c268af69aeca67a5ea2da54ea42dac81)
```

## Limitations

- Cytoscape force-directed canvas layout (`cose`), node tap/double-tap interactions, and theme token styling are structurally and syntactically verified (`node --check`, static contracts, live HTTP serving); interactive pointer rendering will be exercised in the pre-FINAL browser verification pass.

## Acceptance checklist

- [x] Normalized `float32` matrix (`data/cache/word_vectors.npz`) computes top-K cosine similarity via a single `matrix @ vec` dot product (no per-word `token.similarity()` loops).
- [x] WordNet synonyms/antonyms/hierarchy, context+chat co-occurrence, vector neighbors, and deck `in_deck`/`mastery` combine under `WORDMAP_MAX_NODES=60` with an `(lemma, depth, max_nodes)` LRU topology cache.
- [x] `scripts/fetch_vendor_assets.py` vendors pinned Cytoscape `3.30.2` UMD into `frontend/static/vendor/cytoscape.min.js`.
- [x] `graphView.js`, `/wordmap` page, and Word Modal v4 `"Related"` tab (`depth=1`, `max_nodes=20`) wire legend, node status/mastery styling, single-click modal opening, and double-click re-centering.
