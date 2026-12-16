"""
scores_grades.py: join the hand grades back to the system names and build the final results tables.

pipeline: results/graded.csv + grading_key.csv + answers.csv -> results/final_metrics.csv + metrics_by_style.csv
"""
import pandas as pd

from ingest import REPO_ROOT


def main():
    results = REPO_ROOT / "results"
    grades = pd.read_csv(results / "graded.csv", encoding="utf-8-sig")
    key = pd.read_csv(results / "grading_key.csv")
    answers = pd.read_csv(results / "answers.csv")
    metrics = pd.read_csv(results / "metrics.csv")

    # Catch blank cells and typos before they quietly change an average.
    assert len(grades) == len(key), "graded.csv and grading_key.csv have different row counts"
    assert grades["correctness"].isin([0, 1, 2]).all(), "every correctness must be 0, 1, or 2"
    assert grades["evidence_support"].isin(["y", "n"]).all(), "every evidence_support must be y or n"

    # Reveal which system wrote each answer, then attach that answer's style and retrieval scores.
    graded = grades[["grade_id", "correctness", "evidence_support"]].merge(key, on="grade_id")
    graded = graded.merge(answers[["id", "config", "style", "recall_at_5", "reciprocal_rank"]],
                          on=["id", "config"])
    graded["fully_correct"] = (graded["correctness"] == 2).astype(int)
    graded["evidence"] = (graded["evidence_support"] == "y").astype(int)
    graded.loc[graded["config"] == "baseline", "evidence"] = None   # it has no sources to cite

    columns = {"correctness": "mean", "fully_correct": "mean", "evidence": "mean"}
    final = metrics.merge(graded.groupby("config").agg(columns).reset_index(), on="config")
    by_style = graded.groupby(["style", "config"]).agg(
        {"recall_at_5": "mean", "reciprocal_rank": "mean", **columns}).reset_index()

    final.to_csv(results / "final_metrics.csv", index=False)
    by_style.to_csv(results / "metrics_by_style.csv", index=False)
    print(final.round(3).T.to_string(header=False))
    print("\n" + by_style.round(3).to_string(index=False))


if __name__ == "__main__":
    main()