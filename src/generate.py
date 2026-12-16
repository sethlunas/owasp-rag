"""
generate.py: give the LLM the question plus the retrieved chunks, get a cited answer.

pipeline: question + top-k chunks -> one prompt -> Llama (Ollama) -> cited answer
"""
import numpy as np
import ollama
from sentence_transformers import SentenceTransformer

from index import load_chunks
from ingest import REPO_ROOT, load_config
from retrieve import dense_search

NOT_FOUND = "Not found in the provided OWASP sources."

def build_prompt(question: str, chunks: list[dict]) -> str:
    """Combine the rules, the retrieved chunks, and the question into one prompt."""
    sources = []
    for chunk in chunks:
        sources.append(f"[{chunk['id']}]\n{chunk['text']}")
    sources_text = "\n\n".join(sources)

    return f"""Answer the question using only the sources below.

Rules:
1. Use only facts from the sources. Do not use outside knowledge
2. After each claim, cite the source ID in [brackets], copied exactly.
3. If the sources do not contain the answer, reply with exactly this and nothing else:
{NOT_FOUND}

Sources:
{sources_text}

Question: {question}
Answer:"""

def build_baseline_prompt(question: str) -> str:
    """Prompt for the no-retrieval baseline: the question alone, no sources."""

    return f"""Answer this secure-coding question briefly.

Question: {question}
Answer:"""

def ask_llm(prompt: str, llm_cfg: dict) -> str:
    """Send one prompt to the local Ollama model and return its answer."""
    response = ollama.chat(
        model=llm_cfg["model"],
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": llm_cfg["temperature"],
                 "seed": llm_cfg["seed"],
                 "num_ctx": llm_cfg["num_ctx"]},
    )
    return (response.message.content or "").strip()

def main():
    cfg = load_config(REPO_ROOT / "config.yaml")
    chunks = load_chunks(REPO_ROOT / "data" / "chunks.jsonl")
    embeddings = np.load(REPO_ROOT / "data" / "embeddings.npy")
    assert embeddings.shape[0] == len(chunks), "stale embeddings, re-run index.py"
    model = SentenceTransformer(cfg["embedding"]["model"])

    question = "What does SSRF stand for?"

    # (position, score) pairs
    results = dense_search(question, model, embeddings, 
                           cfg["embedding"]["query_prefix"], cfg["retrieval"]["top_k"])
    top_chunks = [chunks[index] for index, score in results] # the real dicts, best first
    prompt = build_prompt(question, top_chunks)
    print(f"Question: {question}")
    print(f"Answer: {ask_llm(prompt, cfg['llm'])}")

if __name__ == "__main__":
    main()