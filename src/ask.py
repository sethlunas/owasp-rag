"""
ask.py: ask SecureCite one question from the terminal.

usage: python src/ask.py "What does SSRF stand for?"
       python src/ask.py "What does SSRF stand for?" --mode baseline
"""
import argparse

import numpy as np
from sentence_transformers import SentenceTransformer

from generate import ask_llm, build_baseline_prompt, build_prompt
from index import load_chunks
from ingest import REPO_ROOT, load_config
from retrieve import dense_search


def main():
    parser = argparse.ArgumentParser(description="Ask SecureCite a secure-coding question.")
    parser.add_argument("question")
    parser.add_argument("--mode", choices=["dense", "baseline"], default="dense")
    args = parser.parse_args()

    cfg = load_config(REPO_ROOT / "config.yaml")

    if args.mode == "baseline":
        # Control group: the LLM answers from memory, with no sources.
        print(ask_llm(build_baseline_prompt(args.question), cfg["llm"]))
        return

    chunks = load_chunks(REPO_ROOT / "data" / "chunks.jsonl")
    embeddings = np.load(REPO_ROOT / "data" / "embeddings.npy")
    assert embeddings.shape[0] == len(chunks), "stale embeddings: re-run index.py"
    model = SentenceTransformer(cfg["embedding"]["model"])

    results = dense_search(args.question, model, embeddings,
                           cfg["embedding"]["query_prefix"], cfg["retrieval"]["top_k"])
    top_chunks = [chunks[index] for index, score in results]
    print(ask_llm(build_prompt(args.question, top_chunks), cfg["llm"]))

    print("\nRetrieved sources:")
    for index, score in results:
        print(f"  {score:.3f}  {chunks[index]['id']}\n         {chunks[index]['url']}")


if __name__ == "__main__":
    main()
