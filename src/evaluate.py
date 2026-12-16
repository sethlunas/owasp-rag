"""
evaluate.py: run every eval question through each configuration and score the results.

pipeline: data/eval_questions.csv -> retrieve -> generate -> results/answers.csv + results/metrics.csv

usage: python src/evaluate.py            (full run)
       python src/evaluate.py --no-llm   (retrieval scores only, takes seconds)

answers.csv is overwritten on every full run. Do the hand grading in a COPY of it.
"""
import argparse
import time

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi

from generate import NOT_FOUND, ask_llm, build_baseline_prompt, build_prompt
from index import load_chunks
from ingest import REPO_ROOT, load_config
from retrieve import dense_search, hybrid_search, tokenize

CONFIGS = ["baseline", "dense", "hybrid"] 


def recall_at_k(retrieved: list[str], gold: list[str]) -> int:
    """Return 1 if any gold section is in the retrieved list, else 0."""
    for section_id in retrieved:
        if section_id in gold:
            return 1    # found one, done
    return 0            # checked everything, no luck


def reciprocal_rank(retrieved: list[str], gold: list[str]) -> float:
    """Return 1 / rank of the first gold section (ranks start at 1), or 0.0 if none was retrieved."""
    for rank, section_id in enumerate(retrieved, start=1): # (1, first), (2, second), ...
        if section_id in gold:
            return 1 / rank
    return 0.0


def run_question(row, config: str, chunks: list[dict], embeddings: np.ndarray,
                 model: SentenceTransformer, bm25: BM25Okapi, cfg: dict, use_llm: bool) -> dict:
    """Run one question through one configuration. Returns one row of answers.csv."""
    # Step 1: retrieve (the baseline skips this)
    start = time.perf_counter()
    results = []
    if config == "dense":
        results = dense_search(row.question, model, embeddings,
                               cfg["embedding"]["query_prefix"], cfg["retrieval"]["top_k"])
    elif config == "hybrid":
        results = hybrid_search(row.question, model, embeddings, bm25, cfg["embedding"]["query_prefix"],
                                cfg["retrieval"]["rrf_k"], cfg["retrieval"]["top_k"])
    retrieval_ms = (time.perf_counter() - start) * 1000

    top_chunks = [chunks[index] for index, score in results]
    retrieved = [chunk["section_id"] for chunk in top_chunks]
    out = {"id": row.id, "config": config, "style": row.style, "answerable": row.answerable,
           "question": row.question, "reference_answer": row.reference_answer,
           "gold_section_ids": row.gold_section_ids, "grading_notes": row.grading_notes,
           "retrieved_ids": ";".join(chunk["id"] for chunk in top_chunks)}

    # Step 2: score retrieval (only makes sense if we retrieved and a right section exists)
    if config != "baseline":
        out["retrieval_ms"] = retrieval_ms
        if row.answerable == "y":
            gold = row.gold_section_ids.split(";")
            out["recall_at_5"] = recall_at_k(retrieved, gold)
            out["reciprocal_rank"] = reciprocal_rank(retrieved, gold)

    # Step 3: generate the answer
    if use_llm:
        if config == "baseline":
            prompt = build_baseline_prompt(row.question)
        else:
            prompt = build_prompt(row.question, top_chunks)
        start = time.perf_counter()
        out["answer"] = ask_llm(prompt, cfg["llm"])
        out["generation_s"] = time.perf_counter() - start
        # The baseline is never told to say "not found", so abstaining isn't scored for it.
        if config != "baseline":
            out["abstained"] = int(NOT_FOUND in out["answer"])
    return out


def summarize(answers: pd.DataFrame) -> pd.DataFrame:
    """Average the per-question scores into one row per configuration."""
    rows = []
    for config, group in answers.groupby("config", sort=False):
        row = {"config": config,
               "recall_at_5": group["recall_at_5"].mean(),       # blanks are skipped
               "mrr": group["reciprocal_rank"].mean(),
               "retrieval_ms_median": group["retrieval_ms"].median(),
               "retrieval_ms_mean": group["retrieval_ms"].mean()}
        if "answer" in group:
            row["generation_s_median"] = group["generation_s"].median()
            row["generation_s_mean"] = group["generation_s"].mean()
            # Right to abstain on unanswerable questions, wrong to abstain on answerable ones.
            row["abstention_accuracy"] = group.loc[group["answerable"] == "n", "abstained"].mean()
            row["false_abstention_rate"] = group.loc[group["answerable"] == "y", "abstained"].mean()
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Run the SecureCite evaluation.")
    parser.add_argument("--no-llm", action="store_true", help="score retrieval only")
    args = parser.parse_args()
    use_llm = not args.no_llm

    cfg = load_config(REPO_ROOT / "config.yaml")
    chunks = load_chunks(REPO_ROOT / "data" / "chunks.jsonl")
    embeddings = np.load(REPO_ROOT / "data" / "embeddings.npy")
    assert embeddings.shape[0] == len(chunks), "stale embeddings: re-run index.py"
    model = SentenceTransformer(cfg["embedding"]["model"])
    bm25 = BM25Okapi([tokenize(chunk["text"]) for chunk in chunks])

    # keep_default_na=False: empty cells stay "" instead of becoming NaN
    questions = pd.read_csv(REPO_ROOT / "data" / "eval_questions.csv", keep_default_na=False)

    # Catch typos in the answer key: a misspelled gold id would silently count as a miss.
    known = {chunk["section_id"] for chunk in chunks}
    for row in questions.itertuples():
        assert row.answerable in ("y", "n"), f"{row.id}: answerable must be y or n"
        gold = str(row.gold_section_ids).split(";") if row.gold_section_ids else []
        assert bool(gold) == (row.answerable == "y"), f"{row.id}: gold ids don't match answerable"
        for section_id in gold:
            assert section_id in known, f"{row.id}: unknown section {section_id}"

    # Warm up both models so the first question's timing isn't mostly loading time.
    dense_search("warm up", model, embeddings, cfg["embedding"]["query_prefix"], 1)
    if use_llm:
        ask_llm("Say ok.", cfg["llm"])

    rows = []
    for config in CONFIGS:
        for row in questions.itertuples():
            print(f"{config:10} {row.id}", flush=True)
            rows.append(run_question(row, config, chunks, embeddings, model, bm25, cfg, use_llm))

    answers = pd.DataFrame(rows)
    metrics = summarize(answers)
    print("\n" + metrics.round(3).T.to_string(header=False))

    if use_llm:
        results_dir = REPO_ROOT / "results"
        results_dir.mkdir(exist_ok=True)
        answers.to_csv(results_dir / "answers.csv", index=False)
        metrics.to_csv(results_dir / "metrics.csv", index=False)
        print(f"\nSaved to {results_dir}")


if __name__ == "__main__":
    main()
