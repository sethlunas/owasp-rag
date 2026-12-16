"""
make_grading_sheet.py: turn results/answers.csv into a blind grading sheet.

Config names are hidden and the answers to each question are shuffled.
results/grading_key.csv records which system wrote which answer. Don't open it until grading is done.
Unanswerable questions are left out: evaluate.py already scores abstention automatically.
"""
import re

import pandas as pd

from index import load_chunks
from ingest import REPO_ROOT, load_config


def cited_text(answer: str, chunks_by_id: dict) -> str:
    """Return the text of every chunk the answer cites, so evidence can be checked in one place."""
    cited = re.findall(r"[\w-]+#[\w-]+", answer)          # e.g. Password_Storage#scrypt
    found = [chunks_by_id[i] for i in dict.fromkeys(cited) if i in chunks_by_id]
    return "\n\n-----\n\n".join(found) if found else "(no valid citation)"


def main():
    results = REPO_ROOT / "results"
    sheet_path = results / "graded.csv"
    if sheet_path.exists():
        raise SystemExit(f"{sheet_path} already exists. Not overwriting your grades.")

    cfg = load_config(REPO_ROOT / "config.yaml")
    chunks_by_id = {c["id"]: c["text"] for c in load_chunks(REPO_ROOT / "data" / "chunks.jsonl")}

    answers = pd.read_csv(results / "answers.csv", keep_default_na=False)
    answers = answers[answers["answerable"] == "y"]

    # Shuffle everything, then group by question: same question together, systems in random order.
    answers = answers.sample(frac=1, random_state=cfg["llm"]["seed"])
    answers = answers.sort_values("id", kind="stable").reset_index(drop=True)
    answers["grade_id"] = answers.index + 1
    answers["cited_text"] = [cited_text(a, chunks_by_id) for a in answers["answer"]]
    answers["correctness"] = ""        # you fill in: 0 wrong, 1 partial, 2 correct
    answers["evidence_support"] = ""   # you fill in: y or n

    sheet = answers[["grade_id", "question", "reference_answer", "grading_notes", "answer",
                     "correctness", "cited_text", "evidence_support"]]
    sheet.to_csv(sheet_path, index=False, encoding="utf-8-sig")   # utf-8-sig: Excel reads it correctly
    answers[["grade_id", "id", "config"]].to_csv(results / "grading_key.csv", index=False)
    print(f"{len(sheet)} answers to grade in {sheet_path}")


if __name__ == "__main__":
    main()