"""
retrieve.py: given a question, find the most relevant chunks.

Design A (dense): embed the question -> dot product with every chunk -> top k
"""
import numpy as np
from sentence_transformers import SentenceTransformer

from index import load_chunks
from ingest import REPO_ROOT, load_config

def dense_search(question: str, model: SentenceTransformer, embeddings: np.ndarray,
                  query_prefix: str, top_k: int) -> list[tuple]:
    """Return the top_k (chunk_index, score) pairs, best first."""
    # bge was trained with this prefix on questions (not on the chunks).
    question_vector = model.encode(query_prefix + question, normalize_embeddings=True)

    scores = embeddings @ question_vector   # (577, 384) @ (384, ) -> (577,)
    ranked = np.argsort(scores)[::-1]
    return [(int(i), float(scores[i])) for i in ranked[:top_k]]

def main():
    cfg = load_config(REPO_ROOT / "config.yaml")
    chunks = load_chunks(REPO_ROOT / "data" / "chunks.jsonl")
    embeddings = np.load(REPO_ROOT / "data" / "embeddings.npy")
    assert embeddings.shape[0] == len(chunks), "stale embeddings: re-run index.py"

    model = SentenceTransformer(cfg["embedding"]["model"])

    question = "What does SSRF stand for?"
    results = dense_search(question, model, embeddings,
                           cfg["embedding"]["query_prefix"], cfg["retrieval"]["top_k"])

    print(question)
    for index, score in results:
        print(f"\n{score:.3f} {chunks[index]['id']}")
        print(chunks[index]["text"][:200])

if __name__ == "__main__":
    main()