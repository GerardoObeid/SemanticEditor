## Justification: Why Dense Embeddings + Exact Lemma Mapping?

A common question when designing this subsystem is: **"If we already know the input word's lemma, why do we need dense vector embeddings at all? Can't we just use a dictionary lookup?"**

Relying strictly on exact lemma dictionary lookups creates critical failure modes in downstream UMR parsing:

### 1. The Polysemy & Sense Disambiguation Bottleneck

A single verb lemma often maps to dozens of distinct PropBank frame senses. For example, the lemma **`run`** maps to over 15 distinct rolesets:

- `run-01`: operate / manage (_"She runs the company"_) $\rightarrow$ `ARG0`: manager, `ARG1`: business
- `run-02`: physical locomotion (_"He ran home"_) $\rightarrow$ `ARG0`: runner, `ARG1`: path
- `run-03`: extend / stretch (_"The road runs along the coast"_) $\rightarrow$ `ARG0`: item, `ARG1`: extent
- `run-04`: encounter (_"We ran into trouble"_) $\rightarrow$ `ARG0`: entity, `ARG1`: encountered

An exact dictionary lookup merely returns all 15 frames blindly. It cannot tell the model which sense fits the current sentence. **Dense vector embeddings solve this by encoding the surrounding sentence context.** A query vector generated from _"She runs the company"_ lands near `run-01` in embedding space, whereas _"The path runs north"_ lands near `run-03`.

### 2. Differentiable In-Training Retrieval ($\mathcal{L}_{\text{ret}}$)

Discrete string dictionary lookups cannot pass gradients. In BiLAD's Phase 3 training:

- The encoder generates a continuous hidden query vector $q_p$ for predicate token $p$.
- We compute an InfoNCE retrieval loss ($\mathcal{L}_{\text{ret}}$) comparing $q_p$ against dense frame vectors $f$.
- This forces the transformer encoder to structure its latent space to directly predict semantic frame concepts. Discrete lookups cannot support this continuous optimization.

### 3. Handling Out-of-Vocabulary (OOV), Idioms, and Informal Text

In real-world text, predicates appear as typos, informal slang, phrasal verbs (_"kick off"_ vs. `start-01`), or novel coinages not present in the hardcoded lemma map. Dense vector search allows fuzzy semantic matching based on embedding proximity, ensuring the parser degrades gracefully.

---

### The Hybrid Solution: Two-Path Retrieval Architecture

To combine mathematical precision with semantic flexibility, BiLAD implements a **Hybrid Retrieval Strategy**:

```
                              Input Text Token
                                     │
                 ┌───────────────────┴───────────────────┐
                 ▼                                       ▼
    [Path A: Deterministic Map]              [Path B: Dense FAISS Search]
      lemma_map.jsonl lookup                 Encoder Hidden Vector q_p
                 │                                       │
                 ▼                                       ▼
     Candidate Frame IDs &                   Top-K Frame Vectors (Cosine Sim)
    Allowed Argument Schema                   Contextual Sense Disambiguation
   (Hard Logit Constraining)                 (Soft Cross-Attention Injection)
                 │                                       │
                 └───────────────────┬───────────────────┘
                                     ▼
                        Pass 1 Sentence Graph Decoder

```

- **Path A (Hard Structural Constraint):** `lemma_map.jsonl` provides $O(1)$ candidate filtering and supplies the exact `roles_list` (`["ARG0", "ARG1", "ARG2"]`) to mask invalid decoder output tokens.
- **Path B (Soft Semantic Conditioning):** `frames.faiss` enables contextual sense selection and continuous representation injection during training ($\mathcal{L}_{\text{ret}}$).

---

Below is the complete `README.md` to document this subsystem in your project repository:

```markdown
# BiLAD Subsystem: PropBank Frame Indexing & Hybrid Retrieval Engine

This module handles **Phase 1** of the BiLAD (Bidirectional Lexicon-Augmented Document Parser) architecture. It extracts raw PropBank frame specifications, builds an exact lemma-to-frame mapping index, and constructs a dense FAISS vector index for contextual frame retrieval and constrained decoding.

---

## 1. Subsystem Architecture & Storage Schema

To keep the pipeline modular, extraction and indexing are strictly decoupled into separate files:
```

propbank_subsystem/
├── extract_propbank.py # Step 1: Downloads XMLs, parses raw jsonl & lemma index
├── build_index.py # Step 2: Formats embedding strings dynamically & builds FAISS IP index
├── test_index.py # Step 3: Tests vector retrieval, lemma lookups & argument schemas
├── frames.jsonl # Output: Pure raw structural frame metadata
├── lemma_map.jsonl # Output: Lemma/alias string -> candidate frame IDs map
└── frames.faiss # Output: L2-normalized FAISS vector index

````

### What We Store in `frames.jsonl` (Raw Data)
Extraction stores pure, unformatted structural data. Formatting decisions are postponed to the indexing stage.

```json
{
  "frame_id": "destroy-01",
  "lemma": "destroy",
  "name": "destruct, demolish",
  "roles_list": ["ARG0", "ARG1", "ARG2"],
  "roles_detail": {
    "ARG0": "destroyer",
    "ARG1": "thing destroyed",
    "ARG2": "instrument of destruction"
  },
  "aliases": [["v", "destroy"], ["n", "destruction"]]
}

````

### What We Store in `lemma_map.jsonl` (Hard Key Lookup)

Maps every lemma and alias to all valid PropBank frame IDs for fast candidate filtering:

```json
{"lemma": "destroy", "frames": ["destroy-01"]}
{"lemma": "run", "frames": ["run-01", "run-02", "run-03", "run-04", "..."]}

```

---

## 2. Dynamic Embedding Text Formatting Strategies

In `build_index.py`, raw frame records are converted into textual representations before passing through the transformer encoder. You can toggle formatting strategies via the `--strategy` flag:

| Strategy             | Formatted Output Example                                                                     | Primary Use Case                                                                |
| -------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| **`full` (Default)** | `"destroy-01: destruct, demolish; ARG0: destroyer; ARG1: thing destroyed; ARG2: instrument"` | Maximizes semantic density by encoding both overall sense and role definitions. |
| **`name_roles`**     | `"destruct, demolish; ARG0: destroyer; ARG1: thing destroyed"`                               | Removes explicit `frame_id` prefix to avoid identifier string bias.             |
| **`compact`**        | `"destroy-01: destruct, demolish [ARG0, ARG1, ARG2]"`                                        | Lightweight summary focusing on role key existence.                             |
| **`id_name`**        | `"destroy-01: destruct, demolish"`                                                           | Minimal definition matching standard dictionary glosses.                        |

---

## 3. How Search & Mapping Work at Runtime

During **Phase 3 (Sentence Parsing)** and **Pass 1 Decoding**, the model utilizes both search paths in tandem:

### Step 1: Exact Lemma Filtering & Role Constraining (Path A)

When processing input token $t$ (e.g., _"demolished"_):

1. Extract lemma $\rightarrow$ `"destroy"`.
2. Lookup `"destroy"` in `lemma_map.jsonl` $\rightarrow$ retrieves `["destroy-01"]`.
3. Load allowed schema $\rightarrow$ `roles_list = ["ARG0", "ARG1", "ARG2"]`.
4. **Decoder Masking:** The autoregressive decoder's next-token logits are masked so it can **only** generate `:ARG0`, `:ARG1`, or `:ARG2` for this predicate, mathematically preventing invalid role hallucinations.

### Step 2: Dense Vector Retrieval & Sense Disambiguation (Path B)

1. Encoder generates contextual hidden vector $q_p \in \mathbb{R}^d$ for token $t$.
2. Query `frames.faiss` using inner-product similarity (equivalent to cosine similarity due to $L_2$ normalization).
3. Retrieve top-$K$ frame embeddings (e.g., distinguishing `charge-01` vs `charge-03` based on sentence context).
4. Concatenate retrieved frame vectors into decoder cross-attention states.
5. Compute InfoNCE Loss $\mathcal{L}_{\text{ret}}$ during training:

$$\mathcal{L}_{\text{ret}} = -\log \frac{\exp(\langle q_p, f^+ \rangle / \kappa)}{\sum_{f \in N_p \cup \{f^+\}} \exp(\langle q_p, f \rangle / \kappa)}$$

---

## 4. Execution Commands

### Step 1: Extract Raw Frames & Lemma Map

Downloads official PropBank XMLs and generates `frames.jsonl` and `lemma_map.jsonl`:

```bash
python extract_propbank.py --output-jsonl frames.jsonl --output-lemma-map lemma_map.jsonl

```

### Step 2: Build FAISS Vector Index

Formats text dynamically (`--strategy full`), computes mean-pooled $L_2$-normalized BART embeddings, and saves `frames.faiss`:

```bash
python build_index.py \
  --input-jsonl frames.jsonl \
  --output-faiss frames.faiss \
  --model-name facebook/bart-base \
  --strategy full \
  --batch-size 64

```

### Step 3: Test Index & Inspect Schemas

- **Inspect word lemmas and argument schemas:**

```bash
python test_index.py --lemma "destroy"

```

- **Run vector similarity search:**

```bash
python test_index.py --query "The committee approved the plan" --top-k 5

```

- **Interactive search mode:**

```bash
python test_index.py --interactive

```
