"""
retrieve.py: given a question, find the most relevant chunks.

Design A (dense): embed the question -> dot product with every chunk -> top k
"""
import re
import numpy as np
from rank_bm25 import BM25Okapi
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

def tokenize(text: str) -> list[str]:
    """Lowercase the text and split it into words (letters and digits only)."""
    return re.findall(r"[a-z0-9]+", text.lower())

def bm25_search(question: str, bm25: BM25Okapi, top_k: int) -> list[tuple]:
    scores = bm25.get_scores(tokenize(question))
    ranked = np.argsort(scores)[::-1]

    return [(int(i), float(scores[i])) for i in ranked[:top_k]]

def rrf_fuse(rankings: list[list[tuple]], k: int, top_k: int) -> list[tuple]:
    """Merge ranked lists with Reciprocal Rank Fusion. Returns (chunk_index, points), best
    first."""
    points = {}
    for ranking in rankings:                                        # each judge
        for rank, (index, score) in enumerate(ranking, start=1):
            points[index] = points.get(index, 0) + 1 / (k + rank)   # each chunk they ranked
    ranked = sorted(points.items(), key=lambda pair: pair[1], reverse=True)

    return ranked[:top_k]

def hybrid_search(question: str, model: SentenceTransformer, embeddings: np.ndarray,
                  bm25: BM25Okapi, query_prefix: str, rrf_k: int, top_k: int) -> list[tuple]:
    """Design B: rank every chunk with dense and BM25, then merge with RRF."""
    n = len(embeddings) # let both judges rank all the chunks
    dense = dense_search(question, model, embeddings, query_prefix, n)
    keyword = bm25_search(question, bm25, n)

    return rrf_fuse([dense, keyword], rrf_k, top_k)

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

    bm25 = BM25Okapi([tokenize(chunk["text"]) for chunk in chunks]) # count words in every chunk
    print("\nBM25:")
    for index, score in bm25_search(question, bm25, cfg["retrieval"]["top_k"]):
        print(f"{score:.3f} {chunks[index]['id']}")

    print("\nHybrid:")
    for index, score in hybrid_search(question, model, embeddings, bm25, cfg["embedding"]["query_prefix"],
                                      cfg["retrieval"]["rrf_k"], cfg["retrieval"]["top_k"]):
        print(f"{score:.4f} {chunks[index]['id']}")

if __name__ == "__main__":
    main()