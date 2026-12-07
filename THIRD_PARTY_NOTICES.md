# Third-Party Notices

Lexidia is MIT licensed. The following direct Python dependencies, NLP models, vendored frontend bundle, and optional lexical sources were inspected during development. Their own licenses and copyright notices remain with their respective distributions; this summary does not replace those texts.

## Direct Python packages

| Package | Version | License metadata | Project |
|---|---:|---|---|
| FastAPI | 0.165.2 | MIT | https://github.com/fastapi/fastapi |
| Uvicorn | 0.55.0 | BSD-3-Clause | https://uvicorn.dev |
| Jinja2 | 3.1.6 | BSD-3-Clause | https://palletsprojects.com/p/jinja/ |
| python-multipart | 0.0.34 | Apache-2.0 | https://github.com/Kludex/python-multipart |
| SQLAlchemy | 2.0.59 | MIT | https://www.sqlalchemy.org |
| Alembic | 1.20.1 | MIT | https://alembic.sqlalchemy.org |
| Pydantic | 2.14.4 | MIT | https://github.com/pydantic/pydantic |
| pydantic-settings | 2.16.4 | MIT | https://github.com/pydantic/pydantic-settings |
| httpx | 0.29.0 | BSD-3-Clause | https://github.com/encode/httpx |
| spaCy | 3.8.18 | MIT | https://spacy.io |
| wordfreq | 3.1.1 | Apache-2.0 | https://github.com/rspeer/wordfreq/ |
| pysrt | 1.1.2 | GPL-3.0 | https://github.com/byroot/pysrt |
| NLTK | 3.10.4 | Apache-2.0 | https://www.nltk.org/ |
| cmudict | 1.1.3 | GPL-3.0-or-later | https://github.com/prosegrinder/python-cmudict |
| fsrs | 6.3.4 | MIT | https://github.com/open-spaced-repetition/py-fsrs |
| NumPy | 2.4.6 | BSD-3-Clause | https://numpy.org |
| pytest (dev) | 9.2.0 | MIT | https://docs.pytest.org |
| Ruff (dev) | 0.17.6 | MIT | https://docs.astral.sh/ruff/ |

## Vendored frontend assets

- **Cytoscape.js (`3.30.2`)**: Vendored UMD build at `frontend/static/vendor/cytoscape.min.js` (`sha256: 83e8c54a6bec655bfd81df07df605649c268af69aeca67a5ea2da54ea42dac81`), downloaded via `scripts/fetch_vendor_assets.py`. Distributed under the MIT license (https://js.cytoscape.org/).
- **YouGlish Embedded Widget (`YOUGLISH_ENABLED`)**: Optional client-side widget (`https://youglish.com/public/emb/widget.js`) loaded only when enabled and inspecting the Word Modal Watch tab; falls back cleanly to a direct external link offline or when disabled. Subject to YouGlish's own terms when enabled online.

## Models, lexical data & phonetics seeds

- **en_core_web_md**: spaCy's medium English pipeline (`3.8.0`), MIT licensed (https://spacy.io/models/en#en_core_web_md).
- **WordNet**: Princeton WordNet lexical database, WordNet license (https://wordnet.princeton.edu/license-and-commercial-use). Stored locally under `data/cache/nltk_data/`.
- **CMU Pronouncing Dictionary (`cmudict`)**: Carnegie Mellon University General American pronunciation dictionary (`cmudict` wrapper metadata GPL-3.0-or-later; http://www.speech.cs.cmu.edu/cgi-bin/cmudict). Powers dictionary IPA enrichment, `/api/phonetics/pronounce/{word}`, and optional minimal-pair expansion.
- **wordfreq**: Multilingual frequency data combining external word lists (https://github.com/rspeer/wordfreq/#sources); Zipf values are computed locally.
- **Curated phonetics seeds**: `data/seeds/phonetics/` (`arpabet_ipa.json`, `simple_symbols.json`, `minimal_pairs.json`) were authored cleanly from public General American ARPABET/IPA correspondences and CMUdict contrasts.

## Optional third-party raw datasets

- No copyrighted books, subtitle archives, or proprietary Kaggle CSV archives are committed to Git. The importers support user-supplied files in `data/raw/` for:
  - Kaggle **Oxford English Vocabulary with IPA and Collocations** CSV
  - Kaggle **10,000 English Words CEFR-labelled** CSV
  - Kaggle **CEFR-levelled English Texts** CSV (`import_calibration_texts_csv`)
  - **Kaikki.org / Wiktionary** JSONL / JSONL.GZ (https://kaikki.org/dictionary/)
  - Generic / OPTED English word-definition CSV
- Operators must comply with the upstream license and attribution terms of any optional dataset placed into `data/raw/`.
- No legacy runtime code, database, or copyrighted media from `D:\progs\IDE\MainProjs\NLP\textAnalytics` was copied (`docs/LEGACY_AUDIT.md`).
