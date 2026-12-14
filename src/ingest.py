"""
ingest.py: turn the chosen OWASP cheat sheets into chunks.

pipeline: make sure the corpus exist -> read the chosen sheets
    -> split on headings -> fix chunk sizes -> save data/chunks.jsonl
"""
import json, re
from pathlib import Path
from collections import Counter

import yaml

# The repo root, worked out from this file's location (src/ingest.py -> owasp-rag/).
# That way paths work no matter which folder the script is ran from.
REPO_ROOT = Path(__file__).resolve().parent.parent

def load_config(path: Path) -> dict: 
    """Read config.yaml and return it as a dict"""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)

def read_sheet_names(path: Path) -> list:
    """Read data/sheets.txt and return a list of sheet names.""" # Step A / E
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

def split_on_headings(text: str) -> list[tuple]:
    """Split one sheet's Markdown into a list of (section_title, section_text).
    
    Returns a list of (section_title, section_text) tuples.
    """ 
    in_fence = False # True while we're inside a ``` code block
    current_title = "" 
    current_lines = [] # list of the section being built
    result = [] 
    
    for line in text.splitlines():
        stripped = line.strip()

        is_fence = (stripped.startswith(("```", "~~~")) and stripped[:3] not in stripped[3:])

        if is_fence:
            in_fence = not in_fence
            current_lines.append(line)
        elif in_fence:
            current_lines.append(line)
        elif line.startswith(("## ", "### ")):
            if current_title:
                result.append((current_title, "\n".join(current_lines).strip()))
            current_title = line.lstrip("#").strip()
            current_lines = []
        elif line.startswith("# "):
            continue 
        else:
            current_lines.append(line)

    if current_title:
        result.append((current_title, "\n".join(current_lines).strip()))
    return result


def fix_sizes(sections: list[tuple], min_words: int, max_words: int, overlap_words: int) -> list[tuple]:
    '''Merge sections that are too small, split ones that are too big.''' # Step C
    merged = []
    pocket = "" # text from small sections, waiting

    # Pass 1: merge, section is too small
    for title, text in sections:
        text = f"{pocket}\n\n{text}".strip()
        pocket = "" # pocket is now empty
        if len(text.split()) < min_words:
            pocket = text # still too small, carry it forward
        else:
            merged.append((title, text)) # big enough: save it

    if pocket:
        if merged:
            old_title, old_text = merged[-1]
            merged[-1] = (old_title, f"{old_text}\n\n{pocket}")
        else:
            merged.append((sections[-1][0], pocket))

    # Pass 2: split, section is too big
    result = []
    for title, text in merged:
        if len(text.split()) > max_words:
            words = text.split()

            for i in range(0, len(words), max_words - overlap_words):
                chunk = " ".join(words[i:i + max_words])
                result.append((title, chunk))
                if i + max_words >= len(words):
                    break
        else:
            result.append((title, text))

    return result

def sluggify(title: str) -> str: 
    """Helper function: 
    E.g.: 'Hashing vs Encryption' -> 'hashing-vs-encryption'
    """
    slug = title.lower().replace(" ", "-")
    return re.sub(r"[^a-z0-9-]", "", slug) # keep only letters, digits, hyphens

def make_chunks(sheet_name: str, sections: list[tuple]) -> list[dict]: 
    '''Turn sections into chunk dicts: id, sheet, section, text (with prefix).''' # Step D
    titles = [title for title, text in sections]
    counts = Counter(titles)
    chunks = []
    seen = {}

    for title, text in sections:
        slug = sluggify(title)
        section_id = f"{sheet_name}#{slug}"

        if counts[title] > 1:
            seen[title] = seen.get(title, 0) + 1
            chunk_id = f"{section_id}-{seen[title]}"
        else:
            chunk_id = section_id

        chunk = {
            "id": chunk_id,
            "section_id": section_id,
            "sheet": sheet_name,
            "section": title,
            "text": f"{sheet_name.replace('_', ' ')} > {title}\n\n{text}",
            "url": f"https://cheatsheetseries.owasp.org/cheatsheets/{sheet_name}_Cheat_Sheet.html#{slug}"
        }
        chunks.append(chunk)

    return chunks


def main():
    cfg = load_config(REPO_ROOT / "config.yaml") # loads configurations as a dictionary
    corpus_path = REPO_ROOT / cfg["corpus"]["path"] 

    names = read_sheet_names(REPO_ROOT / "data" / "sheets.txt")
    print(len(names))

    # Step A: build the path to Password_Storage_Cheat_Sheet.md and print its first 500 characters
    name = "Password_Storage"
    sample_sheet = corpus_path / "cheatsheets" / f"{name}_Cheat_Sheet.md"
    text = sample_sheet.read_text(encoding="utf-8") # for reading a .txt file

    # Step B: testing
    sections = split_on_headings(text)
    print(len(sections))
    for title, body in sections[:3]:
        print(title, "|", len(body.split()), "words")

    # Step C: testing
    merged = fix_sizes(sections, cfg["chunking"]["min_words"], cfg["chunking"]["max_words"], cfg["chunking"]["overlap_words"])
    print(len(merged))
    for title, body in merged[:3]:
        print(title, "|", len(body.split()), "words")

    # Step D: testing
    chunks = make_chunks(name, merged)
    print(len(chunks))
    print(chunks[:2])


if __name__ == "__main__":
    main()