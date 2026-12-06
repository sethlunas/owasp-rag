"""
ingest.py: turn the chosen OWASP cheat sheets into chunks.

pipeline: make sure the corpus exist -> read the chosen sheets
    -> split on headings -> fix chunk sizes -> save data/chunks.jsonl
"""
import json
from pathlib import Path

import yaml

# The repo root, worked out from this file's location (src/ingest.py -> owasp-rag/).
# That way paths work no matter which folder the script is ran from.
REPO_ROOT = Path(__file__).resolve().parent.parent

def load_config(path):
    '''Read config.yaml and return it as a dict.''' # Step A

    with open(f"{REPO_ROOT}/config.yaml", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    return data



def read_sheet_names(path):
    '''Read data/sheets.txt and return a list of sheet names.''' # Step A / E

def ensure_corpus(cfg):
    '''Download the corpus at the pinned commit if it isn't there yet.''' # Step F

def split_on_headings(text):
    '''Split one sheet's Markdown into a list of (section_title, section_text).''' # Step B

def fix_sizes(sections, min_words, max_words):
    '''Merge sections that are too small, split ones that are too big.''' # Step C

def make_chunks(sheet_name, sections):
    '''Turn sections into chunk dicts: id, sheet, section, text (with prefix).''' # Step D

def main():
    cfg = load_config(REPO_ROOT / "config.yaml")
    print(cfg["corpus"]["path"])
    # Step A: build the path to Password_Storage_Cheat_Sheet.md and print its first 500 characters

if __name__ == "__main__":
    main()