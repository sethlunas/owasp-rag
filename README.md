# SecureCite (owasp-rag)

Retrieval-augmented Q&A over a 25-sheet subset of the OWASP Cheat Sheet Series, with citations to the exact
cheat-sheet section. The experiment compares dense-only retrieval against hybrid (BM25 + dense, RRF) retrieval,
with a no-retrieval baseline. CECS 456 (Machine Learning), Fall 2026, final project.

> Setup, corpus download, and evaluation instructions will be added as the code is written.

## Tech stack

Exact versions are pinned in `requirements.txt` (Python 3.11).

| Component | Tool | Why |
|---|---|---|
| Embeddings | sentence-transformers, `BAAI/bge-small-en-v1.5` | Small and fast on a laptop, strong retrieval quality |
| Dense search | NumPy cosine similarity (brute force) | ~600 chunks is tiny: exact results, no extra dependencies |
| Keyword search | rank_bm25 (BM25Okapi) | Standard keyword ranking that catches exact terms like "Argon2id" |
| Fusion | Reciprocal Rank Fusion (k = 60) | Merges the two rankings without needing comparable scores |
| LLM | Ollama, local model (tag pinned in `config.yaml`) | Free and local, so no API key is needed to reproduce results |
| Analysis | pandas, matplotlib | Results tables and charts |
| Config | PyYAML | All settings live in one `config.yaml` |

## Corpus and license

OWASP Cheat Sheet Series (https://github.com/OWASP/CheatSheetSeries), pinned to commit
`f9bd7a92563e79f8e2e5c5da727ca0929fe4cd89`. Licensed under CC BY-SA 4.0. The corpus is downloaded by the
code and is not stored in this repository.

**Corpus snapshot:**

| | |
|---|---|
| Commit | `f9bd7a9` (Nov 29, 2026) |
| Sheets used | 25 of 142, mapped to the OWASP Top 10:2025 (list in `data/sheets.txt`) |
| Size | 84,678 words |
| Chunks | 577 (from 509 heading sections; 422 distinct sections after merging) |

The corpus is pinned so that everyone runs on the exact text the evaluation questions were written against.
See `docs/DESIGN.md` (#2, #3, #4) for the reasoning.
