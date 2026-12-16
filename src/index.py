"""
index.py: turn every chunk into a vector and cache the vectors to disk.

pipeline: data/chunks.jsonl -> bge-small -> data/embeddings.npy
Re-run this whenever ingest.py is re-run.
"""
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from ingest import REPO_ROOT, load_config


def load_chunks(path: Path) -> list[dict]:
    """Read chunks.jsonl back into a list of dicts, in file order."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def embed_chunks(chunks: list[dict], model_name: str) -> np.ndarray:
    """Return one vector per chunk. Row i belongs to chunks[i]."""
    model = SentenceTransformer(model_name) # loads a pre-trained neural network 'BAAI/bge-small-en-v1.5'
    texts = [chunk["text"] for chunk in chunks]
    # Length-1 vectors: cosine similarity becomes a plain dot product.
    return model.encode(texts, normalize_embeddings=True, show_progress_bar=True)


def main():
    cfg = load_config(REPO_ROOT / "config.yaml")
    chunks = load_chunks(REPO_ROOT / "data" / "chunks.jsonl")

    embeddings = embed_chunks(chunks, cfg["embedding"]["model"])
    np.save(REPO_ROOT / "data" / "embeddings.npy", embeddings)
    saved = np.load(REPO_ROOT / "data" / "embeddings.npy")
    assert saved.shape[0] == len(chunks), "embeddings and chunks don't match"

    print(embeddings.shape, embeddings.dtype)
    print("first vector length:", np.linalg.norm(embeddings[0]))


if __name__ == "__main__":
    main()