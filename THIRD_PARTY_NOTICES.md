# Third-Party Notices

Lexidia is MIT licensed. The following direct dependencies were installed and inspected during P0/P1a. Their licenses and notices remain with their respective distributions; this file is a notice summary, not a replacement for those texts.

| Package | Version | License metadata | Project |
|---|---:|---|---|
| FastAPI | 0.165.2 | MIT | https://github.com/fastapi/fastapi |
| Uvicorn | 0.55.0 | BSD-3-Clause | https://uvicorn.dev |
| Jinja2 | 3.1.6 | BSD-3-Clause (distribution) | https://palletsprojects.com/p/jinja/ |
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
| NumPy | 2.4.6 | BSD-3-Clause and other permissive component licenses | https://numpy.org |
| pytest | 9.2.0 | MIT | https://docs.pytest.org |
| Ruff | 0.17.6 | MIT | https://docs.astral.sh/ruff/ |

## Models and lexical data

- **en_core_web_md**: spaCy's medium English pipeline, distributed under the MIT license. Model package metadata and component data notices are included in the installed model distribution. See https://spacy.io/models/en#en_core_web_md.
- **WordNet**: Princeton WordNet lexical database, distributed under the WordNet license. See https://wordnet.princeton.edu/license-and-commercial-use. NLTK downloads the data separately from the Lexidia source tree.
- **CMU Pronouncing Dictionary**: Carnegie Mellon University pronunciation data, redistributed by the `cmudict` package. The dictionary data carries its own CMU notice; the Python wrapper metadata is GPL-3.0-or-later. See http://www.speech.cs.cmu.edu/cgi-bin/cmudict.
- **wordfreq data**: frequency lists combine the external sources documented at https://github.com/rspeer/wordfreq/#sources. Zipf values are computed locally; no separate frequency dataset is committed.

## P1a starter and optional import sources

The generated starter database combines the WordNet, CMU Pronouncing Dictionary, and wordfreq data described above. Its CEFR bands are application-derived approximations, not official WordNet or Council of Europe classifications. The database is generated local state and is not redistributed in Git.

The importer supports user-supplied Oxford-style Kaggle CSV, Kaikki/Wiktionary JSONL (https://kaikki.org/dictionary/), generic/OPTED CSV, CEFR CSV, and IPA CSV. No third-party raw dataset was present in `data/raw/` or copied into the repository during P1a. Operators must review and comply with the license/attribution terms of any dataset they choose to import; support for a format does not assert rights to redistribute that dataset.

No legacy source code, legacy databases, book/subtitle text, generated analysis results, or PDFs are copied into Lexidia. Their inspection is documented in `docs/LEGACY_AUDIT.md`.
