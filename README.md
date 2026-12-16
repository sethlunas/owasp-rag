# SecureCite (owasp-rag)

SecureCite answers secure-coding questions using 25 OWASP cheat sheets. It cites the section each answer came
from, or says "Not found in the provided OWASP sources" when the sheets don't cover the question.

The project compares three systems on the same 25 questions:

| System | How it finds sources |
|---|---|
| Baseline | None. The LLM answers from memory |
| Design A (dense) | Embedding search with `bge-small-en-v1.5` |
| Design B (hybrid) | Embedding search + BM25 keyword search, merged with Reciprocal Rank Fusion (RRF) |

CECS 456 (Machine Learning), Fall 2026, final project (Project 5, individual).

## Results

| | Baseline | Dense (A) | Hybrid (B) |
|---|---|---|---|
| Recall@5 | n/a | 0.737 | 0.737 |
| MRR | n/a | **0.581** | 0.513 |
| Answer correctness (0-2, hand graded) | 1.58 | 1.53 | **1.68** |
| Evidence support (hand graded) | n/a | 16/19 | **17/19** |
| Refused unanswerable questions | not scored | 6/6 | 6/6 |
| Median generation time | 2.9 s | 13.6 s | 16.9 s |

Both designs found a correct section for 14 of the 19 answerable questions. Hybrid's answers scored slightly
higher, but the gap comes from three questions, so it is not strong evidence that hybrid is better in general.

## Setup

You need Python 3.11, git, [Ollama](https://ollama.com/), and about 7 GB of free disk space. No API keys are
needed. The project was developed on an Apple M2 MacBook Air with 16 GB of RAM.

**1. Get the code**

```
git clone https://github.com/sethlunas/owasp-rag.git
cd owasp-rag
```

**2. Install the Python packages**

With conda:

```
conda create -n owasp-rag python=3.11
conda activate owasp-rag
pip install -r requirements.txt
```

Or with venv (macOS/Linux):

```
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**3. Get the LLM** (4.9 GB). Ollama must be running.

```
ollama pull llama3.1:8b
```

**4. Download the corpus and build the index** (about 1-2 minutes)

```
python src/ingest.py
python src/index.py
```

`ingest.py` downloads the OWASP sheets at a pinned commit and should print `577` (the number of chunks).
`index.py` embeds the chunks and should print `(577, 384) float32`.

Run all commands from the repository root.

## Ask a question

```
python src/ask.py "When should I use scrypt?"
python src/ask.py "When should I use scrypt?" --mode baseline
```

The first command uses Design A and prints the answer plus the five retrieved sections with links. The second
answers without any sources. Design B runs through the evaluation below.

## Reproduce the evaluation

**Retrieval only** (about 10 seconds, does not need Ollama, does not change any files):

```
python src/evaluate.py --no-llm
```

Expected: Recall@5 of 0.737 for both designs, and MRR of 0.581 (dense) and 0.513 (hybrid).

**Final results table**, from the saved answers and hand grades:

```
python src/scores_grade.py
```

**Full run** (75 answers, about 15-20 minutes on an M2):

```
python src/evaluate.py
```

The full run overwrites `results/answers.csv` and `results/metrics.csv`. To get the reported files back, run
`git checkout -- results/`.

Retrieval scores should match exactly. LLM answers use temperature 0 and a fixed seed, but their wording can
still vary slightly between runs, and timings depend on the machine. The hand grades apply to the saved
answers in `results/answers.csv`.

## Repository layout

| Path | What it is |
|---|---|
| `config.yaml` | All experiment settings |
| `src/ingest.py` | Downloads the corpus and splits it into chunks |
| `src/index.py` | Embeds the chunks |
| `src/retrieve.py` | Dense search, BM25 search, and RRF |
| `src/generate.py` | Prompts and the Ollama call |
| `src/ask.py` | Command-line question answering |
| `src/evaluate.py` | Runs all three systems on the question set and scores them |
| `src/make_grading_sheet.py` | Builds the blind grading sheet |
| `src/scores_grade.py` | Combines the hand grades with the other metrics |
| `data/sheets.txt` | The 25 cheat sheets used |
| `data/eval_questions.csv` | Questions, reference answers, and correct sections |
| `results/` | Saved answers, grades, and metrics |
| `docs/DESIGN.md` | Why each design decision was made |

## Corpus and license

[OWASP Cheat Sheet Series](https://github.com/OWASP/CheatSheetSeries), licensed under CC BY-SA 4.0. The code
downloads it, and it is not stored in this repository.

| | |
|---|---|
| Commit | `f9bd7a92563e79f8e2e5c5da727ca0929fe4cd89` (Nov 29, 2026) |
| Sheets used | 25 of 142, covering every OWASP Top 10:2025 category |
| Size | 84,678 words |
| Chunks | 577 (422 distinct sections) |

## Models and libraries

| Component | Tool |
|---|---|
| Embeddings | sentence-transformers, `BAAI/bge-small-en-v1.5` |
| Dense search | NumPy cosine similarity |
| Keyword search | rank_bm25 (BM25Okapi) |
| LLM | `llama3.1:8b` (ID `46e0c10c039e`) through Ollama |
| Results | pandas |

Exact package versions are in `requirements.txt`.

## AI use

Claude Code (Anthropic) was used as a pair programmer. It explained concepts, reviewed code, and drafted much
of the code outside the chunking functions, which I integrated, ran, and reviewed. It also helped write the
documentation.

In the evaluation set, q01-q10 are my own questions. Claude drafted q11-q20 and their reference answers from the
cheat sheets, and I approved them. I wrote q21-q25, and Claude reworded them. I graded all 57 answers by hand
with system names hidden. Claude suggested the grading rubric and flagged grades that didn't match it, and I made
every final decision.
