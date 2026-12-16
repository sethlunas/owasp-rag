# SecureCite Design Decisions

Why SecureCite is built the way it is. Each entry records the decision, the options considered, why this one
was chosen, and what it costs.

---

## 1. Corpus: OWASP Cheat Sheet Series

**Decision:** Use the OWASP Cheat Sheet Series as the document collection.

**Options considered:** 
- OWASP Cheat Sheet Series; the official corpus of this project.
- NIST800-53/171; I wanted to switch to a more general corpus that is applicable to any developers in any field of tech.

**Why:** The sheets are clean Markdown with clear `##`/`###` headings, so every chunk maps to a named
section and citations can point to an exact place. They are openly licensed (CC BY-SA 4.0), and they answer
practical secure-coding questions developers actually ask.

**Trade-off:** It's guidance written by volunteers, not a formal standard, and the sheets vary a lot in
length and style.

---

## 2. Pin the corpus to one commit

**Decision:** Use OWASP CheatSheetSeries at commit `f9bd7a92563e79f8e2e5c5da727ca0929fe4cd89`
(Nov 29, 2026), not the latest version.

**Options considered:** Latest version on each run · A pinned commit · A copy of the sheets committed to
this repo

**Why:** OWASP edits the sheets constantly. If the text changes, the chunks change, the retrieval results
change, and the answer key can become wrong. A pinned commit means anyone who runs this gets the exact words
it was evaluated on. Downloading at a pinned commit gives the same guarantee as committing a copy, without
duplicating OWASP's repo.

**Trade-off:** The corpus doesn't get OWASP's newest guidance. That's fine for an experiment, but a real
product would re-index regularly.

---

## 3. A 25-sheet subset mapped to the OWASP Top 10:2025

**Decision:** Index 25 cheat sheets (about 85k words), chosen so every Top 10:2025 category is covered.

**Options considered:** All 142 sheets at the pinned commit · A hand-picked subset mapped to the Top 10

**Why:** Mapping to the Top 10 gives the corpus a clear, defensible scope, and it guarantees the evaluation
questions can cover every category. Two sheets were excluded on purpose: `Access_Control` is an 18-word stub
with nothing to retrieve, and `Secrets_Management` (~8k words) would dominate the index.

**Trade-off:** Questions about topics outside the 25 sheets get "not found," even when OWASP covers them
somewhere else.

---

## 4. Chunk by heading, with size limits

**Decision:** Split each sheet on its `##`/`###` headings (`####` stays inside its parent). Then fix
sizes: merge sections under 40 words into the next section (or the previous one if it's the last in
the sheet), and split sections over 250 words into overlapping pieces (40-word overlap). Each chunk
starts with `Sheet > Section`.

**Options considered:** Fixed-size chunks (e.g., 300 tokens with overlap) · Heading-based chunks ·
A 400-word vs. 250-word size cap

**Why:**
- A heading-based chunk is a named section, so a citation means something ("Password Storage >
  scrypt"). Fixed-size chunks cut mid-thought and make citations vague.
- The splitter tracks code fences, so `#` comments inside code examples (11 across the 25 sheets)
  aren't mistaken for headings.
- The cap was lowered from 400 to 250 words after measuring. bge-small reads at most 512 tokens, and
  these sheets average ~1.6 tokens per word (2.4+ in code-heavy sections). 400 words is ~650 tokens,
  so the end of each chunk would be silently cut off. 250 words is ~400 tokens.
- Small sections (92 of 509, 26 of them empty) are merged because tiny chunks carry little meaning
  but still compete for the 5 retrieval slots.
- The overlap keeps a sentence that's cut at a split boundary whole in at least one piece.
- The `Sheet > Section` prefix puts the title words into the chunk text, so both searches can match
  on them.

**Trade-off:** Chunk sizes still vary, and code-heavy chunks can still exceed 512 tokens and get
truncated. Big sections are split into word windows (250 words, step 210), which flattens line breaks
inside the split pieces, so code in those pieces loses its formatting. Search doesn't care; the LLM sees
slightly messier text.

**Result:** 509 heading sections → 577 chunks (422 distinct sections) across the 25 sheets.

---

## 5. Embedding model: `BAAI/bge-small-en-v1.5`

**Decision:** Use bge-small (384-dimensional vectors) through sentence-transformers.

**Options considered:** `all-MiniLM-L6-v2` · `bge-small-en-v1.5`

**Why:** It's small and fast on an M2 MacBook Air, and stronger than MiniLM on technical retrieval. It stays
fixed across both designs, so the only thing that changes between them is the retrieval method.

**Trade-off:** bge expects a short instruction prefix on queries, which is one more detail to get right.

---

## 6. Vector search: NumPy brute force

**Decision:** Compare the query against every chunk with cosine similarity in NumPy.

**Options considered:** NumPy brute force · FAISS · Chroma

**Why:** With ~600 chunks, checking every one takes milliseconds and gives exact results. No extra
dependency, and every line is explainable.

**Trade-off:** It doesn't scale to millions of chunks. FAISS is the upgrade path if the corpus grows.

---

## 7. Keyword search: BM25

**Decision:** Add BM25 keyword ranking (`rank_bm25`, BM25Okapi) over the same chunks.

**Options considered:** Dense search only · Dense + BM25

**Why:** Dense search matches meaning ("saved logins" ≈ "stored passwords") but can miss rare exact terms
like "Argon2id" or "SSRF." BM25 rewards exact matches on rare words. Testing whether adding it helps is the
core experiment.

**Trade-off:** More moving parts, and slightly slower.

---

## 8. Combine the rankings with Reciprocal Rank Fusion (k = 60)

**Decision:** Merge the dense and BM25 rankings with RRF: each chunk scores `1 / (60 + rank)` per list,
summed across lists.

**Options considered:** RRF · Weighted sum of the two scores

**Why:** RRF uses only ranks, so BM25 scores and cosine scores never have to be made comparable. It has one
parameter, and k = 60 is the standard default from Cormack et al. (2009). A weighted sum would need score
normalization plus a tuned weight, which means more experiments and more risk of tuning to the test set.

**Trade-off:** It ignores how much better the top result scored. A clear winner and a near-tie count the
same.

---

## 9. Experiment design: baseline vs. Design A vs. Design B

**Decision:** Run three configurations on the same questions:
- **Baseline:** the LLM answers with no retrieval
- **Design A:** dense-only retrieval
- **Design B:** hybrid retrieval (dense + BM25, merged with RRF)

**Why:** A vs. B is the core result. The baseline is a control that answers "does retrieval help at all?"
Everything else stays fixed: top-k = 5, the same prompt, the same LLM, the same embedding model.

**Trade-off:** One LLM and one embedding model, so the results may not generalize to other models.

---

## 10. LLM: local model through Ollama

**Decision:** Generate answers with a local ~7–8B instruct model through Ollama, with temperature 0, a fixed
seed, and a pinned model tag. Model: `llama3.1:8b` (Ollama ID `46e0c10c039e`), set in `config.yaml`.

**Options considered:** A paid API (e.g., OpenAI, Anthropic) · A local model through Ollama

**Why:** The instructor has to run the code. A local model needs no API key or account, and costs nothing.
Temperature 0 and a fixed seed keep answers repeatable. A 7–8B model fits in 16 GB of RAM and follows the
"say not found" instruction better than a 3B model.

**Trade-off:** Weaker answers than a frontier API model, and slower generation on a laptop.

---

## 11. Evaluation set: 25 questions, written from the sheets

**Decision:** 25 questions: 19 answerable (8 **exact-term**, 11 **paraphrase**) and 6 unanswerable. Each
answerable question has a reference answer and the section(s) that contain it. q01-q10 were written by hand
from the cheat sheets. q11-q20 were drafted by an AI assistant (Claude) from the cheat sheets and approved by
the author. q21-q25 were written by the author and reworded by Claude. (Planned at 40, cut to 25 for time.)

**Why:**
- The tags show *where* hybrid helps, not just *whether*: exact-term questions should favor BM25, and
  paraphrased ones should favor dense search.
- Unanswerable questions test whether the system says "not found" instead of making something up.
- A question can list more than one correct section when the answer appears in several places, so a correct
  retrieval isn't scored as a miss.
- The questions are a held-out test set: no settings are tuned against them. Settings are frozen before the
  final runs.
- 25 rather than 10: with 10 questions, one lucky or unlucky question moves a score by 10 points. With 19
  answerable questions, it's still about 5 points.

**Trade-off:** Small set, so the results come with wide error bars. Nine of the 11 paraphrases were drafted by
AI, so question style and author can't be separated.

---

## 12. Metrics, and grading by hand

**Decision:** Measure:
- **Recall@5:** whether a correct section is in the top 5
- **MRR:** how high the first correct section ranks
- **Correctness:** graded by hand: 0 wrong, 1 partial, 2 correct
- **Evidence support:** whether the cited section actually backs the answer
- **Abstention accuracy:** whether unanswerable questions get "not found"
- **Latency:** retrieval and generation timed separately

**Options considered:** Hand grading · An LLM grading the answers ("LLM-as-judge")

**Why:** 19 answerable questions × 3 configurations = 57 answers, which is feasible to grade by hand. System
names were hidden while grading, and abstention on the unanswerable questions is scored automatically. Claude
suggested the rubric and flagged grades that didn't match it, and the author made every final decision. That's
more trustworthy and easier to defend than an LLM judge, which has its own biases. Timing retrieval and
generation separately shows where the time actually goes.

**Trade-off:** One grader means some subjectivity. LLM-as-judge is listed as future work.

---

## 13. Reproducibility

**Decision:**
- Exact package versions in `requirements.txt`, including `transformers`, because it affects embeddings
- Generated files (embeddings, indexes) are rebuilt, not committed
- The corpus is downloaded at the pinned commit
- One command runs the full evaluation

**Why:** The instructor runs the code, and the reported results must come out of it. Unpinned packages or
corpus versions could quietly change the numbers.

**Trade-off:** Only the packages the code uses directly are pinned. Their own dependencies can still drift,
which is a small risk accepted to keep `requirements.txt` readable.

---

## 14. Download the corpus with a shallow fetch

**Decision:** `ingest.py` downloads only the pinned commit (`git init` → `git fetch --depth 1 <repo>
<commit>` → `git checkout FETCH_HEAD`), and skips the download if the corpus folder already exists.

**Options considered:** Full `git clone`, then checkout · Shallow fetch of one commit · Committing the
25 sheets to this repo

**Why:** A full clone pulls OWASP's entire history (~2.9 GB). Fetching one commit is ~41 MB and gives
the exact same files. Skipping an existing folder makes re-runs instant.

**Trade-off:** The first run needs git and a network connection.

---

## 15. Chunk IDs: a unique `id` plus a shared `section_id`

**Decision:** Every chunk gets two IDs. `section_id` is `Sheet#slug` (e.g., `Password_Storage#salting`),
where the slug matches the heading's anchor on the OWASP website. `id` is the same, plus `-1`, `-2`, … when
a title appears more than once in a sheet. Chunks are saved to `data/chunks.jsonl` with `id`,
`section_id`, `sheet`, `section`, `text`, and `url`.

**Options considered:** Sequential numbers (chunk 0, 1, 2…) · One heading-based ID · A unique `id` plus a
shared `section_id`

**Why:**
- Heading-based IDs are readable and stable: the answer key can say `Password_Storage#salting`, and it
  still means the same thing after re-running ingest. Sequential numbers shift whenever chunking changes.
- Titles repeat: 252 chunks are pieces of split sections, and Session_Management has the same heading
  twice. So `id` needs a counter to stay unique (577 chunks, 577 unique IDs).
- Retrieval is graded on `section_id`: finding *any* piece of the right section counts as a hit. Grading
  on `id` would punish the system for finding piece 2 instead of piece 1.
- `section_id` is stored as its own field instead of being derived by stripping `-N`, because some
  headings already end in a number ("Case 1" → `case-1`).
- The `url` points to the exact section on the website, so citations are clickable.

**Trade-off:** Slugs are generated by a simple rule (lowercase, spaces → hyphens, drop other characters),
which may not match the website's anchor for every unusual heading.
