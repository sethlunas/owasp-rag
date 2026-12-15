"""
ingest.py: turn the chosen OWASP cheat sheets into chunks.

pipeline: make sure the corpus exist -> read the chosen sheets
    -> split on headings -> fix chunk sizes -> save data/chunks.jsonl
"""
import json, re
from pathlib import Path
from collections import Counter
import subprocess

import yaml

# The repo root, worked out from this file's location (src/ingest.py -> owasp-rag/).
# That way paths work no matter which folder the script is ran from.
REPO_ROOT = Path(__file__).resolve().parent.parent

def load_config(path: Path) -> dict: 
    """Read config.yaml and return it as a dict"""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)

def read_sheet_names(path: Path) -> list:
    """Read data/sheets.txt and return a list of sheet names.""" 
    text = path.read_text(encoding="utf-8") # read file and save it as one string
    text = text.splitlines() # returns a list and breaks text by line boundaries
    sheets = []
    for line in text:
        line = line.strip()
        if line:
            sheets.append(line) # cleans line of spaces, tabs, newlines
    return sheets

def ensure_corpus(cfg: dict) -> Path: 
    """Make sure the OWASP corpus is on disk at the pinned commit. Returns its path.

    If the folder is missing, download ONLY the pinned commit (shallow fetch: 
    ~41 MB instead of the full 2.9 GB history). Either way, verify the commit.
    """
    repo_url = cfg["corpus"]["repo"]
    commit = cfg["corpus"]["commit"]
    path = REPO_ROOT / cfg["corpus"]["path"]

    if not path.exists():
        print(f"Corpus not found. Fetching commit {commit[:7]} ...")
        path.mkdir(parents=True)
        # check=True: stop with an error if any git command fails
        for cmd in (["git", "init", "--quiet"],
                    ["git", "fetch", "--quiet", "--depth", "1", repo_url, commit],
                    ["git", "checkout","--quiet", "FETCH_HEAD"]):
            subprocess.run(cmd, cwd=path, check=True)

    # Reproducibility guard: refuse to run on the wrong version of the sheets
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, check=True,
                          capture_output=True, text=True).stdout.strip()

    if head != commit:
        raise RuntimeError(f"Corpus is at {head[:7]}, expected {commit[:7]}. "
                           f"Delete {path} and re-run to re-fetch.")

    return path

def split_on_headings(text: str) -> list[tuple]:
    """Split one sheet's Markdown into a list of (section_title, section_text).
    
    Returns a list of (section_title, section_text) tuples.
    """ 
    in_fence = False # True while we're inside a ``` code block
    current_title = "" 
    current_lines = [] # list of the section being built
    result = [] 
    
    # Single pass over the sheet, line by line (a small state machine).
    # State: in_fence (inside a code block?), current_title + current_lines
    # (the section being built). A new heading "flushes" the current section.
    for line in text.splitlines():
        stripped = line.strip()   # so indented fences (e.g. in lists) are still detected

        # A fence line opens/closes a code block. A line like ```url``` opens AND
        # closes on the same line, so it's inline code, not a fence.
        is_fence = (stripped.startswith(("```", "~~~")) and stripped[:3] not in stripped[3:])

        # Order matters: check fences first, so a "# comment" inside code is
        # never mistaken for a heading.
        if is_fence:
            in_fence = not in_fence            # toggle: open -> close -> open ...
            current_lines.append(line)         # keep code in the chunk
        elif in_fence:
            current_lines.append(line)         # inside code: plain text, never a heading
        elif line.startswith(("## ", "### ")):
            # New section starts: save the previous one (if any), then reset.
            if current_title:
                # Save the finished section as a (title, text) tuple:
                # join its lines back into one string, then trim blank lines at the edges.
                result.append((current_title, "\n".join(current_lines).strip()))
            current_title = line.lstrip("#").strip()   # "## Salting" -> "Salting"
            current_lines = []
        elif line.startswith("# "):
            continue                           # sheet title, not a section
        else:
            current_lines.append(line)         # regular text (#### stays in its parent)

    # The loop ends without a final heading, so save the last section here.
    if current_title:
        result.append((current_title, "\n".join(current_lines).strip()))
    return result


def fix_sizes(sections: list[tuple], min_words: int, max_words: int, overlap_words: int) -> list[tuple]:
    '''Merge sections that are too small, split ones that are too big.''' 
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
    '''Turn sections into chunk dicts: id, sheet, section, text (with prefix).''' 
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

def save_chunks(chunks: list[dict], path: Path) -> None:
    """Write chunks to a .jsonl file: one JSON object per line."""
    path.parent.mkdir(parents=True, exist_ok=True) # make data/ if it's missing
    with open(path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            # ensure_ascii=False keeps characters like '-' readable instead of \u2011
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

def main():
    cfg = load_config(REPO_ROOT / "config.yaml") # loads configurations as a dictionary

    corpus_path = ensure_corpus(cfg)

    names = read_sheet_names(REPO_ROOT / "data" / "sheets.txt") # 25

    min_words = cfg["chunking"]["min_words"]
    max_words = cfg["chunking"]["max_words"]
    overlap_words = cfg["chunking"]["overlap_words"]

    all_chunks = []

    for sheet_name in names:
        # Read file
        sheet = corpus_path / "cheatsheets" / f"{sheet_name}_Cheat_Sheet.md"
        text = sheet.read_text(encoding="utf-8")

        sections = split_on_headings(text)
        resized = fix_sizes(sections, min_words, max_words, overlap_words)
        chunks = make_chunks(sheet_name, resized)
        all_chunks.extend(chunks)

    save_path = REPO_ROOT / "data" / "chunks.jsonl"
    save_chunks(all_chunks, save_path)

    print(len(all_chunks))


if __name__ == "__main__":
    main()