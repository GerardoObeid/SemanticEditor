# TGF: Text-Graph Fidelity (how it works, formulas, results)

Reference-free: it compares a sentence with its graph and needs no gold graph. Two parts, kept apart (naming agreed 2026-12-13):

- **TGF-C** (content, the headline; also called TGF-core): are the names, numbers, negations and events of the text in the graph, and does the graph add none the text does not support.
- **TGF-R** (relations): are the words that depend on each other in the text connected in the graph. **Preview only, not adopted; no combined score exists.**

Status of everything below: `comparison/01_perturbation/README.md` holds each rule and prediction as they were written BEFORE the code, and the result. Single seed (0). Nothing here is committed.

## 1. TGF-C step by step

### 1.1 Anchors (what is looked for)
| category | text side (spaCy `en_core_web_sm` + GLiNER) | graph side (penman, NOOP model) |
|---|---|---|
| NAME | GLiNER `gliner_medium-v2.1`, threshold 0.7, labels person, organization, location, country, city; kept only if it looks like a proper name (not a pronoun, a capitalised word that is not the first of the sentence) | the `:opN` strings of every `name` node, joined |
| NUM | tokens that are numbers or number words; rules 1.1: month/weekday/decade values and ordinal values are not counted, the pronoun "one" is skipped, "9.8 million" is one number | attributes that carry a number, except polarity, aspect, modal strength, mode, refer-person/number, wiki, degree, `:opN` of names, `:month`, `:weekday`, `:decade` and the value of `ordinal-entity` |
| NEG | a negation cue: spaCy `neg` dependency or one of not, n't, no, never, nobody, nothing, neither, nor, without, none, nowhere (not the abbreviation "No. 24", not inside a title) | `:polarity -` |
| EVT | every spaCy VERB lemma | every concept with a sense number (`lemma-NN`) that is not an abstract predicate (`-91`, `-92`) |
| SAY (diagnostic only, weight 0) | EVT verbs of speech (say, tell, report ...) | EVT concepts of speech |

### 1.2 Matching and counts
For every category and sentence: `t` = text anchors, `g` = graph anchors, `r` = text anchors found in the graph (recalled), `s` = graph anchors supported by the text.
- NAME: a text name is found if it equals a graph name or shares at least half of its tokens (Jaccard on normalised tokens >= 0.5); a graph name is supported if it occurs in the normalised text.
- NUM: `r = s = |multiset intersection|` of the two lists (a value matches only itself).
- NEG: `r = s = min(t, g)` (negations are counted, not placed).
- EVT: a text verb is found if its lemma is a word or alias of some graph event concept (PropBank lemma and aliases); a graph event is supported if one of its word forms occurs in the sentence (a noun counts).
Counts are clamped: `r <= t`, `s <= g`.

### 1.3 Scores
```
R_c = r / t        (1 if t = 0)
S_c = s / g        (1 if g = 0)
F_c = 2 R_c S_c / (R_c + S_c + EPS)            EPS = 1e-9
TGF-C = exp( sum_c  w_c * log(max(F_c, 1e-6)) )    c in NAME, NUM, NEG, EVT
```
- **Rules 4.1 (headline since 2026-12-14; `set_rules("4.1")`)** change two lines of the above and nothing else (NUM is read by `numbers.py` as in 3.0):
  ```
  S_c = max(0, 1 - (g - s) / max(t, 1))        invented anchors counted against the TEXT anchors, as losses are
  TGF-C = exp( sum_c  w_c * log(max(F_c, 0.05)) )   floor 0.05 instead of 1e-6
  ```
  A completely failed category now multiplies the score by 0.05^(1/4) = 0.47 instead of sending it to ~0. The floor is a choice, **not calibrated**; it changes nothing on sets of hundreds of sentences (4.0 and 4.1 agree there), only on small sets. NEG is still matched by count (`r = s = min(t, g)`), so a negation moved to another event still cancels (see 3.10).
- **Weights** `w_c = 0.25` for the four categories (equal), SAY weight 0. Weights derived from self-information were not stable across datasets (experiment 01b), so equal weights were adopted (01c, 01d).
- **Self-adapting weights** (01f): a category is *present* if it has any text or graph anchor; the weights are renormalised over the present categories only when a weighted category is absent; datasets where all four are present keep 0.25 each. If none is present the score is *undefined* (`TGF_defined = False`; a sentence with nothing to judge returns None).
- **Aggregation:** counts are summed over sentences first (micro aggregation), then F and TGF are computed. Sentence-level and document-level TGF are diagnostics only: the geometric mean collapses when a sentence has one or two anchors (one stray anchor makes a category zero). Rank sentences for review by `mismatches = sum_c (t - r) + (g - s)`, not by the sentence TGF.
- **Uncertainty:** 95 % interval from a bootstrap over **documents** (2,000 draws, seed 0), the unit of independence. A difference between two sets: independent document bootstrap of each set when the texts differ (paired when the same sentences).

### 1.4 Rule versions (all reproducible; `T.set_rules(version)`)
| rules | what changes | status |
|---|---|---|
| 1.0 | first definition | kept for reproduction |
| **1.1** | number rules above (months, ordinals, pronoun "one", scale words) | reference: the values published before 2026-12-14 |
| 1.2 | extra negation cues, one cue over coordinated items | not adopted: over-counts text negations (recall 0.93 to 0.78) |
| 1.3 | "one" only as a quantity modifier, no numbers inside named entities, "twenty - one" joined | not adopted (its prediction failed); sensitivity analysis |
| 2.0 | extra category TIME (years, months, days, weekdays, clock times, ranges) beside NUM, rounding fix for "4.1 million", "trillion" | not adopted (two predictions failed); exploratory |
| 3.0 | NUM read by `numbers.py` (regex, no model): value normaliser, named exclusions, optional mentions, no alignments in the score | number module of 4.1 (precision of its misses 0.75, below the 0.80 target set in advance; adopted by the owner's decision because the old extractor was clearly worse) |
| 3.1 | NUM / TIME split | not adopted |
| 3.2 | 3.0 + negation placed on the verb it negates | not adopted (4 real of 48 flagged, hand labelled; 01s) |
| 4.0 | 3.0 + invented anchors counted against the text (`PREC_RULES="rate"`) | exploratory (01t): collapses on small sets |
| **4.1** | 4.0 + floor 0.05 | **headline (2026-12-14, owner's decision after 01t and 01u)** |

### 1.4b The NUM extractor of rules 3.0 (`numbers.py`)
Pure regular expressions and a number-word grammar; same behaviour for any format, with or without alignments (alignments are used only by `audit()`, never in the score).
1. **Normaliser, both sides:** `1,000` = 1000; `1.5 million` = 1500000 (the unscaled 1.5 also accepted, for `:quant 1.5 :scale million`); `three or four hundred billion` = 300e9 and 400e9; `twenty-one`, `one hundred and five`, `two dozen`; `50%` / `50 percent`; clock `8:40`, `9 p.m.`, `1800 UTC`, `2:47 left` (two numbers); `1954-55`; `53,7%` (decimal comma); `63M`; `three and a half`; `.344`; fractions with rounded spellings (`two thirds` = 0.666667, 0.67, 0.667).
2. **Required and optional mentions.** A mention is required unless a named rule excludes it: `one_as_determiner`, `one_ambiguous` (bare "one": required only next to a measure word or after only/just/exactly...), `zero_ambiguous`, `compound_modifier` (`six-sided`), `section_or_list_marker`, `inside_name`, `inside_citation`, `lexical_number` (`dozens`, `a couple`), `decade`, `ordinal_or_fraction`, `range_or_score` (`3-0`, `10-15`), `dimensions`, `phone_or_id`, `scripture_or_ratio`, `timezone_offset`, `parenthetical_conversion`, `anaphoric_number` (`the two`, `you two`), `vague_quantity`, `plus_minus`, `bracketed_fragment`, `repeated_value`, `math_notation`, `implicit_number` (`both`, `once`, `a day`, `every week`, `a mile`), `leading_dot_decimal`. An excluded mention is never a miss; if the graph holds its value it is matched, so that value is not counted against support.
3. **Counts:** t = required mentions, r = required matched, g = required graph values (name operands are optional), s = graph values matched by a required or an optional mention.
4. **Tokenised text** ("30 - day", "months .", "I 'm", as in the UMR release) is detokenised first, so the same rules fire on every dataset; natural text is untouched.
5. **Audit:** `numbers.audit(text, graph, words=None, alignment=None)` returns per mention `covered_by_value`, `excluded(rule)`, `covered_by_alignment` or `missing`. Run with `set_rules("3.0")` or call the module directly.
Result and limits (comparison/01_perturbation/README.md, 01n): NUM F v3 0.824 -> 0.976, expansion 0.770 -> 0.955, release gold 0.853 -> 0.949; of the mentions still reported missing 75% are real (45 of 60, single reader, not an independent test); the ranking v3 vs release on NUM changes direction between the two extractors and their intervals overlap under 3.0.

### 1.5 Reported beside the score (never mixed in)
```
validity.senses   = senses that exist in PropBank / all senses (no -00)
validity.roles    = :ARGn roles that exist in their frame / all :ARGn edges to known frames
completeness.aspect = events with :aspect / events        completeness.modal = events with :modal-strength / events
```
`:aspect` and `:modal-strength` are **not** in the score: a format without them is not penalised (see section 4).

## 2. Relation components (exploratory)

### 2.1 Relation-cue check (`relmarkers.py`; part of the API, not of TGF-C)
A closed English cue set implies a relation label: because / due to / owing to -> cause; if / unless -> condition; although / though / despite -> concession; in order to / so that / so as to / infinitive of purpose -> purpose; when / while / after / before / until / once -> temporal. A single-word cue counts only if spaCy labels it `mark`, `prep`, `advmod` or `pcomp`. Per family, over sentences:
```
recall  = sum_sentences min(cues_in_text, relations_in_graph) / sum cues_in_text      (95 % Wilson interval over cue occurrences)
support = sum_sentences min(cues_in_text, relations_in_graph) / sum relations_in_graph  (low by nature: relations without a cue are legitimate)
```
What counts as "the relation in the graph" comes from the profile of the format (section 4); inverse forms (`:purpose-of`) always count.

### 2.2 TGF-R preview (`relations.py`, `comparison/01_perturbation/tgf_r_preview.py`)
Spans of words per node come from the dataset's own alignments; dependencies from spaCy over the same words.
```
pairs        = content-word dependency arcs (head, dependent): subject, passive subject, object, clausal complement, modifiers, conjunction, prepositional object
LINK recall  = pairs with both words aligned and the two nodes joined by an edge or a path of <= 2 edges / pairs
LINK support = graph edges whose two words are within tree distance <= 2 / graph edges with both nodes aligned
ARG          = the same restricted to argument arcs (subj, subjpass, obj, clause) for recall and to :ARGn edges for support
ROLE         = among subject/object arcs matched by an :ARGn edge, share whose label is plausible (a subject of a verb with an object is :ARG0, a passive subject or object is not :ARG0)
coverage     = pairs with both words aligned / pairs
F = 2RS / (R + S + EPS)
```
Report recall over *aligned* pairs and the coverage separately: with raw recall the score measures the alignments, not the relations.

## 3. Results (sections 3.1-3.9 on rules 1.1 unless stated; **3.10 gives the same results under the headline rules 4.1**; intervals are document bootstraps)

### 3.1 Does it react to damage (01a, 19 operators on T-ours and T-release)
Ten of eleven visible operators drop TGF-C in the intended category and grow with severity (Spearman >= 0.95 on T-ours); blind operators (rename variables, reorder) give exactly 0. Smatch is almost blind to lost negations (drop 0.0005 against 0.090 for TGF-C at 50 % loss). A word list built from the text with cheap rules scores above every dataset: TGF-C is necessary, not sufficient.

### 3.2 Datasets (content)
| set | sentences | TGF-C | names / numbers / negations / events (F) |
|---|---|---|---|
| UMR release gold, deduplicated | 414 (88 documents) | 0.844 {0.799, 0.869} | .880 / .853 / .813 / .834 |
| UMR release gold, duplicates kept | 627 (94 documents) | 0.860 {0.824, 0.880} | .901 / .880 / .821 / .841 |
| ours v1 | 2,271 | 0.828 {0.805, 0.847} | .885 / .710 / .840 / .889 |
| ours v2 | 4,362 | 0.898 {0.887, 0.908} | .929 / .827 / .934 / .908 |
| **ours v3 (current)** | 4,362 | **0.898 {0.887, 0.907}** | .929 / .824 / .934 / .908 |
| expansion model output (not reviewed) | 16,010 | 0.851 {0.843, 0.858} | .910 / .749 / .856 / .899 |
v2 minus release: [0.026, 0.103] (deduplicated), [0.015, 0.071] (duplicates kept); v2 minus v1 on the 98 shared documents [0.064, 0.097]. v3 per category (R / S): names .897 / .964, numbers .805 / .847, negations .930 / .938, events .874 / .945.
Not a clean comparison: different texts and domains, and TGF and our guidelines share an author. Sentence length does not explain the gap (experiment 02c). Label conventions do not change it: converting either dataset to the other's labels leaves TGF-C identical and v3 minus release at [0.025, 0.103] (01l).

### 3.3 Our parser
v2 adapter on T-ours (311 sentences, 18 documents): TGF-C 0.842 [0.791, 0.878] against 0.888 [0.842, 0.917] for the gold of the same sentences; Smatch 0.8016 (constrained).

Three stored parsers on the same 311 sentences (reference-free TGF-C against Smatch, first look, `comparison/02_tgf_on_data/ranking_systems.py`):
| system | Smatch | TGF-C | names / numbers / negations / events (F) | unreadable graphs |
|---|---|---|---|---|
| v2 adapter | 0.8016 | 0.842 [0.791, 0.878] | .844 / .846 / .787 / .893 | 3 |
| adapter 2026-12-05 | 0.7677 | 0.843 [0.802, 0.879] | .870 / .862 / .759 / .887 | 1 |
| first adapter 2026-11-28 | 0.724 | 0.836 [0.765, 0.879] | .861 / .836 / .772 / .881 | 5 |
| gold (reference) | | 0.888 [0.842, 0.917] | .901 / .870 / .877 / .903 | 0 |
Smatch spreads the three systems over 0.08, TGF-C over 0.007; the paired differences of TGF-C are [-0.032, 0.021], [-0.024, 0.053], [-0.030, 0.065] (all include 0). TGF-C does not separate these systems and its order (12-05, v2, 11-28) differs from Smatch's (v2, 12-05, 11-28) only between two systems that are tied. Per-sentence Spearman of fewer mismatches against Smatch: 0.25 pooled (0.22 to 0.28 per system). Reading: the three parsers keep the content of the text about equally well (names, numbers, negations, events); what Smatch rewards (structure, relations, guideline conventions: the older adapters were trained on earlier conventions) is not in TGF-C. With three systems there are three pairs, so this is not a validation of the ranking, and it supports the statement that TGF-C is necessary and not sufficient.

**Fourth system: Model_UMR, the same recipe trained on the UMR release data (2026-12-14).** Conditions are in 3.7. Predictions mapped to our label convention before Smatch (`mapping.to_ours`); unmapped numbers are also stored.
| system | Smatch mapped (unmapped) | TGF-C [95%] | names / numbers (1.1) / negations / events (F) | NUM F rules 3.0 |
|---|---|---|---|---|
| v2 adapter (our data, 3,876 sentences) | 0.794 (0.802) | 0.842 [0.791, 0.878] | .844 / .846 / .787 / .893 | 0.959 |
| Model_UMR | **0.536 (0.540)** | **0.794** [0.756, 0.820] | .763 / .854 / .704 / .865 | 0.922 |
- Paired TGF-C difference: v2 adapter minus Model_UMR [0.007, 0.093]; adapter 2026-12-05 minus Model_UMR [0.015, 0.097]; first adapter minus Model_UMR [-0.015, 0.089]. The Smatch gap (about 0.26) is much larger than the TGF-C gap (0.05): most of it is structure and conventions that the release data does not teach (modal strength and number on the nodes, our relation set), not content. Model_UMR is weakest on negations (.704) and names (.763).
- This is OUR test and OUR conventions, the home ground of the v2 adapter. The test on the release's own sentences is in 3.7.

### 3.4 Relations (preview, v3 against the release gold with their own alignments)
| | v3 | release gold |
|---|---|---|
| word pairs with both words aligned (coverage) | 0.831 | 0.439 [0.207, 0.570] |
| LINK recall, aligned pairs | 0.912 [0.902, 0.920] | 0.909 [0.881, 0.941] |
| ARG recall, aligned pairs | 0.954 [0.948, 0.960] | 0.957 [0.922, 0.989] |
| ARG support | 0.783 [0.774, 0.793] | 0.820 [0.745, 0.869] |
| ROLE plausibility | 0.972 | 0.987 |
Relation-cue recall, v3 / release gold (profile `umr-release`): cause 0.943 / 0.846, condition 0.760 / 0.533, concession 0.948 / 0.571, purpose 0.743 / 0.636, temporal 0.899 / 0.738 (release counts 7-42, intervals wide). Relabelling half of the `:cause` edges lowers the cause recall from 0.943 to 0.420 while TGF-C does not change by construction.
Reading: on relations the two are equal where both can be judged; v3 is ahead in content, in alignment coverage and in validator conformance, not in attachment.

### 3.5 Format conformance (official UFAL validator, not TGF)
Sentence-level messages per 1,000 sentences: v2 87 (4,362 sentences), UMR release gold 1,475 (duplicates kept) to 1,935 (deduplicated), mostly missing `:aspect` and alignments in the release layout. v3: 198 sentence-level messages in 4,362 sentences, no real loop (169 are the validator reading relative clauses as loops; 29 events without `:aspect` left on purpose).

### 3.6 The line AMR (converted) -> UMR release -> ours, data only (comparison/02_tgf_on_data/evolution.py, 2026-12-13)
Same metric and rules for every group (TGF-C rules 1.1, document bootstrap). "AMR converted" = the release's `partial` blocks (auto-converted from AMR), non-Minecraft files only (standing decision; the Minecraft files are 26,241 of 30,044 partial blocks), deduplicated by text: 3,704 sentences in 224 documents. There is no original AMR in the project (AMR 3.0 is licensed).
| group | sentences / docs | TGF-C [95%] | names | numbers (1.1) | negations | events | NUM F rules 3.0 |
|---|---|---|---|---|---|---|---|
| AMR converted (release partial) | 3,704 / 224 | 0.746 [0.682, 0.804] | .767 | .551 | .850 | .863 | 0.921 |
| UMR release gold (native, dedup) | 414 / 88 | 0.844 [0.799, 0.869] | .880 | .853 | .813 | .834 | 0.949 |
| ours v1 | 2,271 / 99 | 0.828 [0.805, 0.847] | .885 | .710 | .840 | .889 | 0.878 |
| ours v3 | 4,362 / 200 | **0.898** [0.887, 0.908] | .929 | .824 | .936 | .908 | 0.980 |
- Reading: the line is not monotone. AMR converted is clearly lowest; release gold and our first version (v1) are not separated (0.844 vs 0.828, intervals overlap); v3 is above both. The converted-AMR TGF-C is depressed by the old NUM matcher (0.551 under 1.1, 0.921 under 3.0), so its real gap to the release gold is smaller than the headline suggests.
- Fairness check: the release text is whitespace-tokenised and ours is not. Detokenising the text before extraction moves TGF-C by 0.001-0.002 (AMR converted 0.746 -> 0.745, release gold 0.844 -> 0.846), so tokenisation does not explain the differences for names, negations and events.
- Limits: the converted groups are silver (machine conversion, not reviewed); the release gold is small (414); v1 and v3 are ours, so this is not a comparison of annotation quality by independent readers. TGF-C measures content fidelity only (3.4 and the relation cues cover relations).

## 4. Formats, profiles and labels (library)
- `formats.py`: `detect_format(graphs)` returns `umr`, `umr-release`, `amr`, `penman` or `unknown` from the graphs (share with `:aspect`/`:modal-strength`, `:wiki`; unreadable graphs give `unknown`). A profile lists which edge labels and concepts express each relation family (`umr-release` adds `:reason` to cause; `amr` also accepts concepts such as `cause-01`, `have-condition-91`).
- The content categories read any PENMAN graph, so UMR and AMR work unchanged; a format that is not PENMAN needs an adapter that converts it first (none written).
- `labels.py`: `to_ours` / `to_release` convert `:reason`, `:poss`, `:destination`, `:list-item` (and inverse forms; `:wiki` dropped) so datasets can be compared on equal terms.
- Tested on UMR (v3, release gold) and on AMR-derived graphs in UMR layout; no native AMR corpus is available offline. English only.

## 5. How to run
New to the library? `evaluation/tgf/tutorial.ipynb` walks through one sentence, the extracted anchors, damaged graphs, pooled versus per-sentence scores, the rules versions, TGF-R and the limits (about 3 minutes).

```
# score any sentences.jsonl (text, graph, id in sent_id or uid), with per-sentence lists
OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/score_file.py --input FILE --out FOLDER
# corpus score, format detection and relation table (python)
from evaluation.tgf.api import score;  score(rows)     # rows: [{"text", "graph", "doc_id"?}]
venv/bin/python -m evaluation.tgf.api --input FILE --out res.json
venv/bin/python -m pytest -q comparison      # 19 tests
```
Per-sentence lists: `missing_quantities.json`, `missing_event_verbs.json` (the verb list is noisy: light verbs, "according to"), `sentence_scores.jsonl`, `summary.json`.

## 6. What it does not do
- It checks what can be read from the text: it does not say whether each relation is the right one, whether an argument has the right role, or whether the document level is right. TGF-R is a coarse preview.
- Its extractors are heuristic (spaCy, GLiNER, cue lists); their accuracy has never been measured on a hand-checked sample. Examples of known errors: years inside legal citations, "one" in "no one", numbers inside titles, "according to" and light verbs in the event list.
- It has not been validated against humans and has not been shown to rank parsers like Smatch (planned: stored predictions of several systems on T-ours, a blind sample read by two people).
- A "better dataset" claim needs more than TGF: equal-amount training of one model and a blind human comparison.

### 3.7 Model_Our_UMR against Model_UMR at equal size, on both tests (comparison/02_tgf_on_data/matrix_2x2.py, 2026-12-14)

**The two models.** Same base model, recipe, decoding and seed; **2,712 training sentences each**. *Model_Our_UMR* = our dataset v2, a uniform random sample over sentences of its train split (seed 0; all 173 documents; dev = 9 of our documents, 175 sentences; best epoch 4, dev Smatch 0.798). *Model_UMR* = the UMR release without Minecraft and without the release-test documents (199 documents: 287 gold + 2,425 silver converted from AMR, 89% silver; dev = release dev, 62 sentences; best epoch 4, dev Smatch 0.491). Qwen3-1.7B + LoRA (r 32, alpha 64, dropout 0.05), lr 2e-4, 5 epochs, batch 4 x accum 2, warm-up 0.05, weight decay 0.01, greedy decoding with balanced brackets and PropBank roles. No overlap of either with T-ours, the release test or the release dev. (The 3,876-sentence v2 adapter is not part of this comparison; it is the parser of section 3.3. A v3 arm was not run.)

**Tests.** T-ours: 311 sentences, 18 documents. T-release: 61 sentences, 30 documents (60 after 2026-12-16, see 3.13; the values of this section are the earlier ones on 61). Smatch with `release=True` on both sides (drops :wiki, :poss -> :possessor); mapping to our labels gives the same numbers. TGF-C rules 1.1, NUM rules 3.0.

| test | model | Smatch | TGF-C [95%] | names / numbers / negations / events | NUM F 3.0 | cue recall |
|---|---|---|---|---|---|---|
| T-ours | **Model_Our_UMR** | **0.797** | **0.857** [0.793, 0.900] | .826 / .867 / .842 / .895 | 0.973 | 0.905 [0.830, 0.949] |
| T-ours | Model_UMR | 0.540 | 0.794 [0.756, 0.820] | .763 / .854 / .704 / .865 | 0.922 | 0.695 [0.596, 0.778] |
| T-release | **Model_Our_UMR** | **0.526** | 0.679 | .721 / .444 / .788 / .843 | 0.875 | 13 cues: not interpretable |
| T-release | Model_UMR | 0.481 | 0.653 | .509 / .545 / .800 / .816 | 0.706 | |

Paired TGF-C, Model_Our_UMR minus Model_UMR (document bootstrap): T-ours [0.017, 0.101]; T-release [-0.057, 0.185]. Per-sentence mean Smatch: T-ours 0.805 [0.787, 0.820] against 0.546 [0.526, 0.567]; T-release 0.505 [0.466, 0.546] against 0.463 [0.429, 0.504] (overlap). The TGF-C interval of a single model on T-release has an unusable lower bound (about 0.025: resamples where a category has no anchors); do not quote it. Cue recall: Wilson intervals over cues, optimistic (section 3.8).

**Conclusions (what the intervals support):**
1. **At equal size, Model_Our_UMR is better on our test**: Smatch 0.797 against 0.540, TGF-C paired difference [0.017, 0.101] (excludes 0). It keeps names and negations better (.826 / .842 against .763 / .704) and more relations the text announces (cue recall 0.905 against 0.695).
2. **On the release test it is not worse and is ahead in Smatch** (0.526 against 0.481); TGF-C does not separate them and the per-sentence Smatch intervals overlap; 61 sentences: a direction, not a measurement.
3. **The Smatch gap on our test (0.26) is much larger than the TGF-C gap (0.06)**: mostly structure and conventions, not the facts of the sentences.
4. **Pre-registered criterion for the full claim** ("at equal size our data gives the better model"): the equal-size model beats Model_UMR on T-ours with the paired TGF-C interval excluding 0 and is not below it in Smatch on T-release. **Met.**
5. **Each model across the two tests:** Model_UMR scores higher on OUR test than on its own release test (Smatch 0.540 against 0.481, TGF-C 0.794 against 0.653). Both models score lower on the release test (Model_Our_UMR by 0.27 in Smatch), so the tests differ in difficulty (61 sentences, includes transcribed speech); comparing one model across two tests is not controlled, only models on the same test are.

**Not separated:** the conventions of the two datasets and the way they were produced (ours revised by model agents, the release 89% converted from AMR); one seed; a small release test.

### 3.8 Relations: Model_Our_UMR and Model_UMR (comparison/02_tgf_on_data/matrix_relations.py, 2026-12-14)

Only the cue-recall part of TGF-R can be measured: LINK/ARG recall needs alignments and the sentence parsers do not output them. Cue recall = text cues (cause, condition, concession, purpose, temporal) that have a graph relation of that family; profile `umr-release` for every graph; Wilson intervals treat cues as independent, so they are optimistic.

| T-ours (95 cues) | cause (6) | condition (12) | concession (4) | purpose (26) | temporal (47) | pooled recall [95%] |
|---|---|---|---|---|---|---|
| gold | 1.00 | 0.83 | 1.00 | 0.92 | 0.94 | 0.926 |
| Model_Our_UMR | 1.00 | 0.83 | 0.50 | 0.88 | 0.96 | 0.905 [0.830, 0.949] |
| Model_UMR | 0.00 | 0.67 | 0.50 | 0.73 | 0.79 | 0.695 [0.596, 0.778] |

- Model_UMR loses relations clearly on T-ours; the intervals do not overlap, but are optimistic (cues in one sentence are not independent). The largest gap is `cause` (6 cues only: a pointer, not a rate): Model_UMR writes other forms instead of `:cause`, partly the convention gap that the profile cannot fully absorb.
- On T-release there are 13 cues in all (0 to 5 per family): nothing can be said.

### 3.9 The data line under rules 3.0 (full TGF-C; comparison/02_tgf_on_data/evolution_rules30.py, 2026-12-14)

Same groups and bootstrap as 3.6; only NUM changes (regex module). Rules 1.1 in brackets.

| group | sentences | TGF-C [95%] | names / numbers / negations / events (F) |
|---|---|---|---|
| AMR-converted | 3,704 | 0.847 [0.822, 0.860] (0.746) | .767 / .917 / .850 / .863 |
| release gold | 414 | 0.867 [0.834, 0.884] (0.844) | .880 / .949 / .813 / .834 |
| ours v1 | 2,271 | 0.872 [0.854, 0.890] (0.828) | .885 / .876 / .840 / .889 |
| ours v3 | 4,362 | **0.937** [0.929, 0.943] (0.898) | .929 / .975 / .936 / .908 |

Under 3.0 the line is almost monotone: AMR-converted is lowest, release gold and v1 overlap, v3 is clearly above all. Most of the earlier gap of the AMR-converted group was the old number matcher. Names, negations and events are unchanged by the rules. The v3 file is read live here (NUM 0.975 vs 0.976 in the snapshot run).

### 3.10 Rules 4.1: gold sets, data line, models and damage (comparison/02_tgf_on_data/{rules41_compare,analysis_data_line,paired_data_line}.py, comparison/01_perturbation/inject_balanced.py with TGF_RULES=4.1; 2026-12-14)

**Decision.** The owner asked that lost content count for more than small relative errors and that invented content not cancel; after the one-document pilot and the runs below, rules 4.1 became the headline. This was decided after seeing the results (no pre-registered rule for 4.1 itself; 01t had its own predictions for 4.0). Rules 1.1 stay reproducible for the values published before. Single seed, document bootstrap.

**One-document pilot (d0364, 15 sentences, 188 tokens; comparison/01_perturbation/pilot_one_document.py).** Starting at TGF 0.970 / Smatch 1.000, 15 kinds of damage at 1, 2 and 4 edits, eight configurations. Rejected: errors per 100 tokens (`exp(-lambda E)`: treats an event like a negation, starts at 0.69 on the gold because of spaCy-gold disagreements, saturates) and weights proportional to the anchors (less sensitive to the rare, serious categories). Kept: 4.0 with the soft floor (= 4.1).

**Gold sets (01u, rules41_compare.json).** TGF-C 1.1 / 3.0 / 4.1: v3 0.898 / 0.936 / 0.932; release gold 0.844 / 0.867 / 0.843; T-ours gold 0.888 / 0.916 / 0.912. 4.0 and 4.1 agree on every set of at least 300 sentences.

**The data line (01v, analysis_data_line.json; 01w, paired_data_line.json), rules 4.1:**

| group | sentences / docs | TGF-C [95%] | names / numbers / negations / events (F) |
|---|---|---|---|
| AMR-converted | 3,704 / 224 | 0.824 [0.801, 0.834] | .765 / .896 / .846 / .794 |
| release gold | 414 / 88 | 0.843 [0.778, 0.865] | .874 / .932 / .807 / .768 |
| release gold without the spoken narrative | 275 | 0.828 [0.759, 0.857] | .874 / .934 / .779 / .741 |
| ours v1 | 2,271 / 99 | 0.864 [0.845, 0.884] | .873 / .859 / .842 / .884 |
| ours v2 | 4,362 / 200 | **0.931** [0.922, 0.938] | .924 / .965 / .934 / .901 |
| ours v3 (`v3/reviewed`) | 4,362 / 200 | **0.932** [0.924, 0.939] | .924 / .970 / .935 / .901 |
| expansion (UNREVISED parser output; 137 excluded rows dropped) | 15,873 / 719 | 0.923 [0.919, 0.928] | .920 / .947 / .924 / .904 |
| v3 + expansion | 20,235 / 919 | 0.926 [0.922, 0.930] | .921 / .954 / .926 / .903 |

Differences (document bootstrap): v2 minus v1, same 98 documents [0.054, 0.087]; v2 minus release gold [0.063, 0.153]; v1 minus AMR-converted [0.019, 0.073]; **not separable:** release gold vs AMR-converted [-0.039, 0.051], v1 vs release gold [-0.009, 0.087]; v3 minus v2, same documents [0.000, 0.003].
Reading: monotone line; v2 clearly above v1 and the release; the revision of v3 (369 of 4,362 graphs changed) and the step from unrevised parser output to revised v3 (0.923 vs 0.932) are almost invisible to TGF-C, because the parser is already nearly as faithful on names, numbers, negations and events; what the revision corrects (roles, senses, structure) is what TGF-R and Smatch would have to see. Under 1.1 the AMR-converted group looked clearly lowest (0.746) because of its numbers (NUM F 0.551 vs 0.917 under the module).
SAY (beside, rules 4.1): F1 / precision release 0.657 / 0.493, v1 0.901 / 0.866, v2 0.924 / 0.878.

**Models (rules41_compare.json), 1.1 / 3.0 / 4.1:** T-ours: Model_Our_UMR 0.857 / 0.882 / 0.875, Model_UMR 0.794 / 0.809 / 0.740; difference 0.063 / 0.073 / 0.135, paired lower bound 0.017 / 0.030 / 0.059 (the upper bound under 4.1 is an artefact of resamples where a category has no anchors: not quoted). Model_UMR is lower in all four categories under 4.1 (.744/.912/.559/.792 vs .803/.971/.844/.889). T-release (61 sentences): Model_Our_UMR 0.679 / 0.805 / 0.748, Model_UMR 0.653 / 0.696 / **0.349**: Model_UMR has NUM F = 0 there, so its 4.1 value is set by the floor and is not a measurement; the paired lower bound 0.018 is not counted as independent evidence. The ranking of the two models does not change under any rules.

**Damage test (01r on the same 14 sentences, rules 4.1; inject_balanced_r41.json).** Inventing now costs as much as losing at 25% and 50% (spurious names/numbers/events/negations: 0.955-0.961 and 0.899-0.904; deleting: 0.955-0.976 and 0.904-0.946); at 100% inserted anchors equal the text anchors, precision is 0, and the score is at the floor (0.473; names deleted 0.691, numbers 0.812, events 0.693). The 12 damages TGF-core does not see are still at 1.000, including **negation moved to another event** (count matching) and a spurious concept or relation. Smatch at 100% ranges 0.911-0.992. TGF-R values unchanged within 0.003 (link F1 after deleting events 0.299). One graph event of the 14 sentences differs from the 01t run (EVT graph anchors 58, was 59) because `v3/reviewed` was revised after that run.

**What 4.1 does not do:** it does not fix the NEG cancellation; it does not see invented concepts that are not names, numbers, negations or events; the floor 0.05 is not calibrated; the NUM module does not meet its own precision target; one seed.

### 3.11 The models on the T-ours test with v3 labels (comparison/02_tgf_on_data/matrix_v3test.py, 2026-12-14; predictions from the parser session)

13 of the 311 reference graphs of T-ours changed from v2 to v3; TGF-C and cue recall do not use the reference graph, so only Smatch depends on the labels. Smatch with `release=True` on both sides; rules 4.1 (1.1 in `matrix_v3test.json`). Systems: Model_Our_UMR_v3 (2,712 sentences of v3; its inventory has 10 extra rolesets, so "v3 vs v2" mixes labels and inventory), Model_Our_UMR_v2 (2,712 of v2, scored again against the v3 labels), Model_UMR (release data; **new inference run on Kaggle**).

| T-ours, v3 labels (311) | Smatch | TGF-C 4.1 [95%] | names / numbers / negations / events (F) | cue recall |
|---|---|---|---|---|
| Model_Our_UMR_v3 | 0.779 (sentence mean 0.790 [0.769, 0.808]) | 0.870 [0.825, 0.899] | see json | 0.863 |
| Model_Our_UMR_v2 | 0.797 (0.804 [0.787, 0.820]) | 0.875 [0.813, 0.910] | .803 / .971 / .844 / .889 | 0.905 |
| Model_UMR | 0.550 (0.555 [0.531, 0.581]) | 0.776 (interval not quoted: resamples with an empty category) | see json | 0.695 |

- Paired TGF-C 4.1: v3 arm minus v2 arm [-0.036, 0.042] (not separable); v3 arm minus Model_UMR [0.006, upper bound an artefact]; under 1.1 the last one is [-0.030, 0.070].
- **The v3-labelled arm is not better than the v2 arm** on this test (Smatch 0.779 vs 0.797; per-sentence intervals overlap), and the confound of labels and inventory cannot be separated.
- **Inference noise of Model_UMR:** the new run differs from the earlier one in 104 of 311 outputs (same adapter, greedy decoding, other environment): TGF-C 4.1 0.740 -> 0.776, Smatch 0.540 -> 0.550. Differences of 0.03-0.04 in TGF-C for this model are within that noise. The brief table used the earlier run.
- T-release on 60 sentences (one left out, see 3.13): Smatch 0.521 (v3 arm) / 0.482 (Model_UMR), TGF-C 4.1 0.773 [0.386, 0.855] / 0.723 [0.369, 0.811], cue recall 0.769 / 0.538. The Model_Our_UMR v2 arm was not recomputed on 60 (on all 61: Smatch 0.526, TGF-C 0.748). On all 61 the old values were Smatch 0.516 / 0.481 and TGF-C 0.778 / 0.349; the 0.349 of Model_UMR was a single sentence, explained in 3.13.

**Paired Smatch (smatch_paired.py, smatch_paired.json), Model_Our_UMR (v3 arm) minus Model_UMR, per-sentence mean, document bootstrap:** T-ours 0.228 [0.185, 0.265] (better on 293 sentences, worse on 18); T-release (60) 0.033 [-0.009, 0.076] (better on 36, worse on 24). With the one-sided Smatch of 3.13: T-ours 0.239 [0.198, 0.279], T-release 0.057 [0.014, 0.099]. Cue recall on T-ours: 0.863 vs 0.695 (gold 0.926, 95 cues). The full-61 values are kept in `smatch_paired_full61.json` and `matrix_v3test_full61.json`.

### 3.12 Consistency of our data across text sources (consistency_by_source.py, 2026-12-14; rules 4.1)
TGF-C by source, document bootstrap inside each source (consistency_by_source.json). v3 reviewed: Wikinews 0.941 (44 docs), open-licence corpus 0.926 (29), Wikipedia 0.927 (40), Cosmopedia 0.919 (56), TinyStories 0.949 (23), arXiv abstracts 0.853 (8 docs, 44 sentences, interval [0.426, 0.970] unusable). Expansion (unrevised parser output): news 0.928 (85), Wikipedia 0.921 (99), Cosmopedia stories 0.906 (111), how-tos 0.915 (72), TinyStories 0.922 (176), arXiv 0.893 (176; names .851). Within 0.03 of v3 in every source with enough documents; the weakest category varies (events in news and Wikipedia, numbers in the stories of the expansion, names in arXiv); the cases were not read.

### 3.13 Where we are (2026-12-17/18): the sentence that scored zero, Smatch across conventions, and what was tried and not adopted

**Data version of the numbers in sections 3.11 to 3.13.** They were measured on v3 as it stood on 2026-12-17/18, before the corrections of 2026-12-25 (1,655 reviewed and 84 expansion graphs changed afterwards). They are not current values for v3 and have not been recomputed. The v3 reviewed and expansion TGF values in particular should be measured again before they are quoted. I did not check whether the gold graphs of T-ours were among the corrected ones. `tutorial.ipynb` reads the current v3 file when run and stores no numbers.

**Why Model_UMR had NUM F 0 on the release test.** One sentence (a list of four prices, "VA (37.7 cents); Utah..."): Model_UMR wrote each price as a percentage-entity inside a rate and repeated the four prices with invented `:quant 1 :unit dollar`. That gave 8 unsupported numbers out of 24 graph number anchors, NUM precision 0, NUM F 0, and the floor then dragged TGF-C to 0.349. Model_Our_UMR has no unsupported number there. The sentence was left out of the release test **after seeing the score** (disclosed in the brief); the release test now has 60 sentences (30 documents). The cause (cents read as percentages plus repetition on a long list) is a hypothesis, not tested. The metric itself was not changed for this.

**Smatch across two conventions** (`smatch_without_conventions.py`, `smatch_one_sided.py`). Step 1, equivalent forms made the same on both sides: drop `:wiki`; `:possessor` and `:poss` one relation; `:reason` -> `:cause`; drop `:quote` edges; replace an abstract top `say-91` wrapper by its content. Effect on the gap Model_Our_UMR minus Model_UMR: T-ours 0.230 -> 0.228, T-release 0.038 -> 0.033 (small). Step 2, one-sided Smatch: predicted `:aspect` / `:modal-strength` triples that match nothing leave the precision denominator; recall unchanged. It adds 0.014 (T-ours) and 0.026 (T-release) to Model_Our_UMR. It is fair only if those extra triples are correct, which was **not checked** (half of Model_Our_UMR's 256 such triples on T-release match nothing). Dropping aspect and modal-strength altogether is not a valid normalisation (it changes content) and flipped the T-release result. Values: T-ours Smatch 0.774 / one-sided 0.787 (Model_Our_UMR) vs 0.547 / 0.548 (Model_UMR); T-release (60) 0.510 / 0.536 vs 0.477 / 0.480. On the release's own test the model trained on our data is "not worse and probably better" (one-sided gap [0.014, 0.099]; plain gap includes zero); TGF-C there is not separable (0.773 vs 0.723).

**Rules 4.2 (copula, exploratory, NOT adopted; `copula_rule42.py`).** A text verb "be" or "have" counts as found when the graph has an abstract -91/-92 predicate. TGF-C 4.1 -> 4.2: release gold 0.843 -> 0.848, v1 0.864 -> 0.867, v2 0.931 -> 0.933, v3 0.932 -> 0.935, T-ours Model_Our_UMR 0.870 -> 0.871, Model_UMR 0.776 -> 0.776. Everyone rises a little; the release-v3 gap goes 0.089 -> 0.087. The headline stays rules 4.1. Detokenising the release text changes the release gold only 0.843 -> 0.847, so the gap is not a tokenisation convention.

**Noisy sentences and documents (comparison/results/2026-12-17/02_tgf_on_data/REPORT_review*.md).** The reviewer's correction of the 3,104 long expansion sentences moved TGF-C 0.923 -> 0.925 overall (1,477 corrected sentences 0.908 -> 0.916; names and numbers up, negations not). TGF does **not** find the noisy sentences (AUC 0.515 [0.494, 0.535], length alone 0.541) nor the noisy documents (279 documents with 4+ labels: TGF-C Spearman -0.107, best lift 1.12 for negations, equal to the source baseline). Labels come from one reviewer on long sentences only.

**Latest data by source** (`latest_by_source.py`, REPORT_latest_by_source.md; before = snapshot of the morning of 2026-12-17). TGF-C v3 0.932 (unchanged), expansion 0.923 -> 0.926. By source, expansion: news 0.930, Wikipedia 0.925, Cosmopedia how-to 0.915, Cosmopedia stories 0.912, TinyStories 0.922, arXiv 0.898 (names 0.855: citation lists, "et al."). The per-source rerun on the data after the later arXiv corrections was stopped before it reached the expansion (v3 unchanged: 0.932, arXiv 0.854). The corrections of that day fix roles, particles and duplicates, which TGF-C does not see.

**Filters for text-side false positives (filters_compare.py, REPORT_filters.md): compared, not adopted.** Token patterns (spaCy Matcher) lost no true names in five sets and helped arXiv (+0.011 TGF-C) and slightly the release; a parse rule (root tagged NOUN) helped the release most but removed 10-45% true names; a stricter GLiNER threshold removed 70-80% true names. Decision: the headline stays rules 4.1; this is the record if a reviewer asks about arXiv's lower name score.

**What is still open:** the 0.05 floor is uncalibrated; the NUM module precision (0.75) is below its 0.80 target; NEG is matched by count; TGF-R is not validated by hand; rules 4.1 was adopted after seeing results; one seed; the exclusion of one release-test sentence and the one-sided Smatch were chosen after seeing results; the aspect/modal values written beyond the reference were not checked; no human validation of the graphs.

## 7. Worked examples (real output of the code, 2026-12-14, rules 1.1)

One sentence, one good graph, two damaged graphs. Everything below was produced by `metric.TextSide`, `metric.collect`/`scores` and `relations.RelationSide`.

```
text : Maria did not buy 3 books because the shop closed .
good : (b / buy-01 :ARG0 (p / person :name (n / name :op1 "Maria")) :ARG1 (k / book :quant 3)
        :polarity - :cause (c / close-01 :ARG1 (s / shop)))
```

### 7.1 TGF-C on the example

**Step 1, anchors.** Text side (spaCy + GLiNER, section 1.1) and graph side (penman):

| category | text anchors | graph anchors |
|---|---|---|
| NAME | Maria | Maria (the `:op1` of the `name` node) |
| NUM | 3 | 3 (`:quant`) |
| NEG | not | `-` (`:polarity -`) |
| EVT | buy, close | buy-01, close-01 |

**Step 2, counts** per category as `[t, r, g, s]` = text anchors, text anchors found in the graph, graph anchors, graph anchors the text supports: NAME [1,1,1,1], NUM [1,1,1,1], NEG [1,1,1,1], EVT [2,2,2,2].

**Step 3, scores.** `R = r/t = 1`, `S = s/g = 1`, `F = 2RS/(R+S) = 1` in all four categories, so `TGF-C = exp(0.25 log 1 + ... ) = 1.0`.

**A damaged graph** (the graph says 5 books and drops the negation):
```
(b / buy-01 :ARG0 (p / person :name (n / name :op1 "Maria")) :ARG1 (k / book :quant 5) :cause (c / close-01 :ARG1 (s / shop)))
```
| category | [t, r, g, s] | R | S | F |
|---|---|---|---|---|
| NAME | [1,1,1,1] | 1 | 1 | 1 |
| NUM (text 3, graph 5: a value matches only itself) | [1,0,1,0] | 0 | 0 | 0 |
| NEG (text "not", graph has no polarity; with g = 0, S = 1 by convention) | [1,0,0,0] | 0 | 1 | 0 |
| EVT | [2,2,2,2] | 1 | 1 | 1 |

`F = 0` is floored at 1e-6 inside the logarithm, so `TGF-C = exp(0.25 (0 + 2 ln 1e-6 + 0)) = 0.001`. One wrong number and one lost negation take the sentence from 1.0 to 0.001: this is why sentence-level TGF is a diagnostic only, and the real score sums `t, r, g, s` over all sentences first and takes F and the geometric mean once (section 1.3).

### 7.2 TGF-R (preview) on the same example

**Step 1, pairs from the text.** spaCy parses the words and the content-word dependencies are kept as pairs (head, dependent, kind):
(buy, Maria, subj), (buy, books, obj), (books, 3, mod), (closed, shop, subj), (buy, closed, clause): 5 pairs.

**Step 2, which words belong to which node (alignment).** The library default is the rule-based aligner (`pipeline/aligner.py`), so every graph is treated alike; the dataset preview of 3.4 used the datasets' own alignments instead. Here: `b` = word 4 (buy), `p` = Maria (1), `k` = books (6), `c` = closed (10), `s` = shop (9). The number `3` (word 5) is an attribute value, not a node, so it has no node.

**Step 3, coverage and recall.**
- *Coverage* = pairs with both words aligned / all pairs. (books, 3) has an unaligned word, so coverage = 4/5 = 0.80.
- *LINK recall* = of the aligned pairs, those whose two nodes are joined by an edge or a path of at most 2 edges: buy-Maria (edge `:ARG0`), buy-books (`:ARG1`), closed-shop (`:ARG1`), buy-closed (`:cause`) = 4/4 = 1.0.
- *LINK support* = graph edges whose two words are within tree distance 2 in the text parse: `:ARG0`, `:ARG1`, `:cause`, `:ARG1` = 4/4 = 1.0. (Edges with an unaligned end are counted as "unjudged", not as errors.)
- *ROLE plausibility* = for subject/object pairs joined by an `:ARGn` edge, a simple rule: the subject of a verb that has an object should be `:ARG0`; a passive subject or an object should not. Checked: buy-Maria (ARG0, ok), buy-books (ARG1, ok), closed-shop (a subject of a verb without object, accepted) = 3/3.

**Two damaged graphs, real output:**

| graph | LINK recall (pairs recalled / aligned) | ROLE | what happened |
|---|---|---|---|
| `:cause` replaced by `and` between the two events | 4/4 (unchanged) | 3/3 | the clause pair is still joined by a path `buy - and - close` of 2 edges; LINK ignores labels; 2 edges are unjudged because `and` has no word |
| `:ARG0` and `:ARG1` swapped (books agent, Maria patient) | 4/4 (unchanged) | **1/3** | the attachment is right and the roles are wrong: only ROLE sees it |

Reading: LINK says *are the words that depend on each other connected?* and is deliberately blind to the label. A wrong label is caught only by ROLE (and only for subject/object arcs) and by the relation-cue check (section 2.1: "because" implies `:cause`; the `and` graph above has no cause relation, so the cue check reports it). None of them is combined with TGF-C.

To reproduce: `T.TextSide().anchors(text)`, `T.graph_anchors(graph)`, `T.collect`, `T.scores` for C; `relations.RelationSide(spacy.load("en_core_web_sm")).counts(text, graph)` for R.
