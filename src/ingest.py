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

def load_config(path: Path) -> dict: 
    """Read config.yaml and return it as a dict"""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)

def read_sheet_names(path: Path) -> list:
    '''Read data/sheets.txt and return a list of sheet names.''' # Step A / E
    text = path.read_text(encoding="utf-8") # read file and save it as one string
    text = text.splitlines() # returns a list and breaks text by line boundaries
    sheets = []
    for line in text:
        line = line.strip()
        if line:
            sheets.append(line) # cleans line of spaces, tabs, newlines
    return sheets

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
    corpus_path = REPO_ROOT / cfg["corpus"]["path"] 

    names = read_sheet_names(REPO_ROOT / "data" / "sheets.txt")
    print(len(names))

    # Step A: build the path to Password_Storage_Cheat_Sheet.md and print its first 500 characters
    print(corpus_path)
    sample_sheet = corpus_path / "cheatsheets" / "Password_Storage_Cheat_Sheet.md"
    text = sample_sheet.read_text(encoding="utf-8") # for reading a .txt file
    text = text[:500]
    print(text)

if __name__ == "__main__":
    main()