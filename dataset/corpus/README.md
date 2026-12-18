# corpus: the source texts of our dataset

Where our texts come from and how we fetched them. The texts are public, open-licence documents taken from Hugging Face datasets; we use only the texts, never the labels.

| file or folder | what |
|---|---|
| `raw.jsonl` | the corpus after cleaning: 1,066 documents (33,683 sentences), the pool the 919 documents of v1, v2 and v3 were drawn from |
| `removed.jsonl`, `summary.json`, `id_map.json` | what our cleaning removed and why; counts by origin, domain and length; the renumbering of the ids |
| `downloads/raw.jsonl` | EVERY downloaded document, once, before cleaning: 1,109 rows with a `batch` field (`first_set` 355, `bal_tinystories` 130, `bal_arxiv_papers` 112, `long_set` 106, `b100_arxiv` 86, `first_set_refetched_whole` 65, `b100_cosmo_wikihow` 60, `b100_wikipedia` 53, `b100_tinystories` 49, `b100_cosmo_stories` 48, `bal_cosmo_stories` 45); `_cache/` holds per-batch fetch caches and is not versioned |
| `downloads/sources.json` | per batch and per source: licence read from the dataset card, requested and kept counts, failures |
| `fetch_texts.py` | THE download script: `python3 dataset/corpus/fetch_texts.py [--batch NAME]` (standard library and the public Hugging Face datasets-server API; no token). `--help` and the header of the file list the options |
| `build_corpus.py` | merges the downloads, cleans them (drops maths, markup, tables) and writes `raw.jsonl` |
| `make_corpus.sh` | the whole sequence in order, as documentation of how the corpus was made |

Limits. We did not re-run `make_corpus.sh`: it needs the network, and we renumbered the ids of `raw.jsonl` afterwards (`dataset/code/parse/renumber_corpus.py`), so `build_corpus.py` refuses to overwrite it while `id_map.json` exists. We moved the per-source fetch caches and the rejected-document files out of the repository; a new fetch recreates the caches.
