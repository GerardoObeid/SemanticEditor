# 01_perturbation: does TGF react to damage, and how self-adaptive is it?

Two parts, both CPU only, no cost. Everything is written to `comparison/results/<date>/01_perturbation/`.

## 01a `run.py`: who sees what
- **Question.** When a good graph is damaged in one known way, does TGF drop, in the right category, in proportion to how much was damaged? Does Smatch see the same damage?
- **Variable.** Operator (19) x severity (5, 10, 25, 50 % of the sentences that have a target for it).
- **Fixed.** Gold graphs of T-ours (311) and T-release (61); the text is never touched; seed 0; frozen TGF weights from `evaluation/tgf/results/full.json`; damaged sentences are nested across severities; one unit of damage per sentence.
- **Operators.** TGF-visible: `NAME-del NAME-chg NUM-chg NUM-del NEG-drop NEG-add EVT-rep EVT-del SAY-del SAY-add INS-NAME INS-EVT INS-NUM`. TGF-blind by design (Smatch sees them): `ROLE-swap ASPECT-chg MODAL-chg REWIRE`. Invariance controls (nothing may change): `RENAME-vars REORDER`. `EVT-del` and `SAY-del` turn the event concept into the non-event `thing` (node and arguments stay).
- **Command.** `venv/bin/python comparison/01_perturbation/run.py` (about 20 min, mostly Smatch). Options `--ops`, `--sets`, `--no-smatch`.
- **Output.** `cells.json` (every cell: TGF, drop, per-category drop, document-bootstrap 95 % interval of the drop, Smatch and role-agnostic Smatch drop), `who_sees_what.md` (one row per set and operator: monotonicity by Spearman, intended category yes/no, never above the original, verdict).
- **Reading rules.** TGF must be exactly invariant under `RENAME-vars` and `REORDER`. Smatch is a hill-climbing search, so it can move by a few thousandths under a reorder: that is its noise floor, reported next to the verdict, not a failure of TGF. An absolute role-agnostic Smatch is not bounded by 1 (see `00_common/scorer.py`): only drops are reported.

## 01b `weights.py`: the self-adaptive weights
TGF weights `w_c = -log p_c / sum_k -log p_k` come from the pooled text-anchor shares of the compared sets, so the same graphs can score differently depending on what they are compared with. Five checks:
1. **Stability** of the weights across pools: v2, v1, release gold, release without file 0004, T-ours, T-release, a pool with twice and one with half the negation sentences, 200 random halves (by document) of the pooled set.
2. **Pool dependence**: TGF of release gold, v1 and v2, and the drop of each operator at 25 %, scored under each weight set; does the value move, does the order move.
3. **Adaptive vs fixed vs equal** weights: which detects injected errors best (drop of TGF, and drop divided by the standard deviation of the paired document-bootstrap drop).
4. **Geometric vs arithmetic mean** when a whole category is wiped out (all negations dropped, all names deleted); **rare category**: sampling spread of TGF for subsets of 25 to 1,000 sentences, with NEG having about 3 % of the anchors.
5. **Verdict**, decided by the rule below.

**Rule written BEFORE the numbers exist.** The weights count as stable if, over the natural pools (v1, v2, release gold, release without file 0004, T-ours, and the 200 halves), no weight differs from the frozen one by more than 0.05 AND the order release gold < v1 < v2 is the same under every weight set. The operator ranking counts as stable if its Spearman correlation with the ranking under frozen weights is at least 0.9 for every weight set. If both hold, the recommendation is **the standard measure with the released fixed weights**; if not, TGF is **only for comparisons inside one study** (weights from the sets being compared), and per-category F is reported next to it. T-release (61 sentences) and the NEG-enriched pools are reported but do not decide the verdict: the first is too small, the others are made on purpose to stress the weights.

- **Command.** `venv/bin/python comparison/01_perturbation/weights.py` (the text side of about 7,000 sentences, a few minutes, cached in `results/<date>/01_perturbation/anchors_pools.pkl`; the cache of the 2026-12-10 run was moved out of the repository and is rebuilt on the next run).
- **Output.** `weights.json`, `weights.md`.

## Tests
`venv/bin/python -m pytest -q comparison/01_perturbation comparison/00_common`

## 01c `variants.py`: is a second version of TGF worth it?
Written BEFORE any variant is scored. Question: do two changes make the measure more robust without losing what it detects? Change one thing at a time, so there are four versions, all computed from the same per-sentence counts (a variant is only a weight vector; "merge EVT and SAY" = SAY weight 0, because speech anchors are already counted inside EVT on both sides; SAY stays as a reported diagnostic):

| version | categories in the score | weights |
|---|---|---|
| V1 (current) | NAME NUM NEG EVT SAY | pooled self-information, frozen from `full.json` |
| V1-equal | same five | equal (0.2) |
| V1-merged | NAME NUM NEG EVT | pooled self-information over four |
| V2 | NAME NUM NEG EVT | equal (0.25) |

**Acceptance rule for adopting V2** (all must hold, otherwise V1 stays and the result is reported anyway):
- A1 the order release gold < v1 < v2 holds;
- A2 at least 12 of the 13 visible operators have a drop interval above 0 at 25 % on T-ours (document bootstrap);
- A3 RENAME-vars and REORDER give exactly 0, and the four blind operators give exactly 0;
- A4 the known ladder holds on the 195 shared-task test sentences: release gold > Orange > Sema (the true order by ju:mætf: 0.222 and 0.185), with the paired sentence-bootstrap interval of each difference above 0;
- A5 no category carries more than 0.40 of the weight;
- A6 the mean relative drop over the visible operators at 25 % is at least 75 % of V1's;
- A7 regression: V1 reproduces the TGF of `evaluation/tgf/results/full.json` within 0.001.
Reported, not decisive: gold vs silver (silver is human AMR converted automatically, so its fidelity is not predicted), a corrupted-gold floor, two word-list graphs built from the text alone (one with TGF's own tagger, which is an upper bound by construction; one with cheap rules), and how much the speech-event damage is diluted when SAY leaves the score.

Command: `venv/bin/python comparison/01_perturbation/variants.py` (CPU, minutes). Output: `variants.json`, `variants.md`.

### 01c result (2026-12-10; the rule above was not changed)
**V2 is not adopted: it fails A1, A2 and A6; V1 stays.** Nothing passes A4. What the study showed:
- **Merging EVT and SAY removes the sensitivity to speech damage** (adding speech events costs 0.195 in V1 and 0.008 in V2) and changes the dataset order: with SAY out, v1 (0.808) falls below release gold (0.818). The v2 > release gold result holds in every version (0.869 vs 0.818 in V2).
- **Equal weights over the five categories (V1-equal) pass everything except A4**, with a smaller mean relative drop (0.044 against 0.056) and no dependence on the pool. It is a candidate if the weights have to be fixed by design; it was not the version the rule was written for.
- **A4 fails for every version:** TGF cannot order the two shared-task systems (Orange - Sema interval contains 0 in all four), and gold - Orange is above 0 only in the two four-category versions. The two systems differ mostly in structure, which TGF does not read.
- **A word list beats human gold:** a graph built from the text alone with cheap rules scores 0.93 (V1), above release gold (0.76 on these sentences) and above v2 (0.88 on the data set). TGF is therefore a necessary condition (nothing stated is lost or invented), not a quality score. A7 first showed False through a float comparison on a gap of exactly 0.001; the tolerance was fixed and the run repeated (only that row changed).

**Added after the result above (exploratory, not part of the first rule):** `V1-merge-only` = V1 weights with the SAY weight moved onto EVT (NAME .141, NUM .204, NEG .312, EVT .343, SAY diagnostic only). It isolates the merge from the re-weighting that V1-merged also does.

## 01d `core.py`: TGF-core on our data and the UMR release, in the layout of the brief
Written BEFORE TGF-core is scored on these tables. **TGF-core** = NAME, NUM, NEG, EVT with equal weights 0.25; speech (SAY), validity and completeness are reported beside it as convention-specific modules, not inside the score. Reason given before the numbers: speech is written differently in the release and in our data (release gold: 45 sentences with `say-91` and 117 with `:quote`; v2: 0 of each), and TGF's rules follow our convention.

Material: (a) the dataset table of the brief (release gold 414, without file 0004, v1 2,271, v2 4,362, v2 on the documents shared with v1); (b) injected errors on T-ours (311, 18 documents) and on T-release (61, 30 documents; never scored under TGF-core before), the 11 non-speech visible operators, the 4 blind ones and the 2 invariance controls, at 5/10/25/50 %.

**Decision rule** (all must hold to adopt TGF-core as the definition; otherwise V1 stays):
- C1 v2 is above release gold (interval of the difference above 0, sentences resampled independently) AND v2 is above v1 on the shared documents (document bootstrap, same documents drawn for both, interval above 0);
- C2 on T-ours at 25 %, at least 9 of the 11 non-speech visible operators have a document-bootstrap interval above 0; on T-release at 25 %, at least 9 of 11 have a drop >= 0 (61 sentences are too few for intervals);
- C3 the 4 blind and the 2 invariance operators give exactly 0 on both sets, at every severity;
- C4 on T-ours, at least 9 of the 11 visible operators have Spearman >= 0.9 between severity and drop.
Reported, not decisive: v1 against release gold, the ladder (from 01c), the word-list ceiling, SAY / validity / completeness beside each row.

Command: `venv/bin/python comparison/01_perturbation/core.py`. Output: `core.json`, `core.md`.

### 01d result (2026-12-10; rule above not changed): TGF-core is adopted by the rule
All of C1-C4 hold. TGF-core: release gold 0.818, v1 0.808, v2 0.869; v2 - release gold [0.027, 0.078]; v2 - v1 on 98 shared documents [0.059, 0.091]; v1 - release gold [-0.038, 0.019] (not distinguishable). On T-ours 10 of the 11 non-speech visible operators have an interval above 0 at 25 % (`NUM-del` does not), all 11 have Spearman 1.0; on T-release 10 of 11 have a drop >= 0 (`NUM-del` is negative, as in V1: unsupported release numbers). Blind and invariance operators are exactly 0 on both sets. Caveats that stay: the 01c criteria were written knowing V1 and V2 numbers on T-ours (the T-release run and the document-level intervals are new); a word list with cheap rules scores 0.914 under TGF-core, above every dataset; release speech support is 0.66 against 0.89 in v2 (the convention effect that motivated dropping SAY).

## 01e Number rules 1.1: stop marking the cases that are conventions of the tagger, then score both again
Written BEFORE the rules are run. The audit of the numbers TGF-core calls missing or unsupported (v2 and release gold) found cases where text side and graph side write the same fact differently. Rules **1.1** change only these, and only the NUM category; rules 1.0 (the numbers above) stay available and unchanged:
- graph side: do not count `:month`, `:weekday`, `:decade` values, nor `:value` of an `ordinal-entity` (months and ordinals are written as numbers in the graph, as words in the text);
- text side: do not count the pronoun "one" (spaCy POS PRON); join a number and the magnitude word after it ("9.8 million" is one anchor, 9800000) so both sides write the same value.
**Predictions** (decision rule: all must hold to adopt rules 1.1; otherwise 1.0 stays):
- P1 NUM F does not fall on release gold, v1 or v2, and rises on at least two of the three;
- P2 on T-release, `NUM-del` at 25 % has a drop >= 0 (the anomaly was explained by unsupported numbers; if it stays negative, that explanation is wrong);
- P3 `NUM-chg` and `INS-NUM` keep a document-bootstrap interval above 0 on T-ours;
- P4 the decision rule C1-C4 of 01d still holds under rules 1.1.
Reported: how much NUM F rises, the dataset table and the damage tables again, and what is left of the missed and unsupported numbers (the worklist of cases that are neither marking nor convention).
Command: `TGF_RULES=1.1 venv/bin/python comparison/01_perturbation/core.py` (text side re-tagged, a few minutes). Output: `core_r11.md`, `core_r11.json`.

### 01e result (2026-12-10; predictions above not changed): rules 1.1 are adopted
Rules 1.0 reproduce the earlier `core.json` byte for byte; rules 1.1 are a switch (`T.set_rules`, environment variable `TGF_RULES`). **P1-P4 all hold.**
- **P1** NUM F rises on every dataset: release gold 0.753 -> 0.853, v1 0.646 -> 0.710, v2 0.726 -> 0.827. TGF-core: release gold 0.818 -> 0.844, v1 0.808 -> 0.828, v2 0.869 -> 0.898.
- **P2** the T-release anomaly is gone: `NUM-del` drop at 25 % was -0.016, now 0.0 (50 %: 0.011). It is neutral, not detected, with 12 eligible sentences.
- **P3** `NUM-chg` [0.029, 0.058] and `INS-NUM` [0.038, 0.099] keep intervals above 0 on T-ours.
- **P4** C1-C4 hold: v2 - release gold [0.033, 0.078]; v2 - v1 on 98 shared documents [0.064, 0.097]; v1 - release gold [-0.043, 0.010].
- **Held-out check** (the 195 shared-task test sentences, not audited when the rules were designed; the rules were designed on v2 and release gold, so the table above is in-sample): NUM F gold 0.774 -> 0.897, Orange 0.601 -> 0.663, Sema 0.645 -> 0.683. The gain is larger for gold than for the systems, so the number category now separates gold from systems better.
- **What is left in v2 under rules 1.1:** 179 missed integers 1-10, 109 larger integers, 21 years, 4 decimals; 237 graph numbers with no number in the text. These are the worklist for the dataset session (annotation choices and genuine omissions); they are no longer explained by marking.

### Disclosures added 2026-12-11 (after a review by the schema session; no rule above was changed)
- **Forking path.** TGF-core is the same weight vector as V2. The 01c rule rejected V2 (A1 order, A2 detection, A6). Only afterwards was the 01d rule written, and V2 passes it. The reason for dropping speech (release gold has `say-91` in 45 sentences and `:quote` in 117, v2 has neither) is a convention fact, and A2/A6 counted the speech operators, so they were biased against dropping speech. But the order was: rule rejected, new rule written, same version adopted. Treat TGF-core as exploratory, not as confirmed by the first rule.
- **Bootstrap unit.** The dataset intervals in 01d/01e and the v2 - release difference were first computed by resampling sentences, which ignores correlation inside a document and makes intervals too narrow. The document-bootstrap versions are now in `core.md` / `core_r11.md` (braces `{}` in the table). Rules 1.1: release gold {0.799, 0.869}, v1 {0.805, 0.847}, v2 {0.887, 0.908}; v2 - release gold [0.026, 0.103] (rules 1.0: [0.019, 0.105]); v1 - release gold [-0.051, 0.034]. v2 - release still excludes 0 and v1 vs release is still not separable. The decision rule C1 used the sentence interval and is unchanged; the document intervals are the ones to quote.
- **Known limit.** NEG is matched by count per sentence, so a negation moved to the wrong event is not detected. A `NEG-move` operator (blind by design) is not built.
- **Not rerun under rules 1.1:** the word-list baseline (0.914 on the 195 sentences, rules 1.0).

## 01f Self-adapting weights (rule written 2026-12-11 BEFORE the code change)
Problem: a category with no anchor in the text and none in the graph keeps its weight and contributes F = 1, so on a small sample or a single sentence
TGF is the geometric mean of the present categories raised to (sum of their weights) < 1, a small unexplained discount. Wanted: TGF also usable per sentence.

Rule (`evaluation/tgf/metric.py: scores`): a category is PRESENT if it has at least one anchor in the text or in the graph (text > 0 or graph > 0). The weights
of the present categories are renormalised to sum to 1; absent categories drop out. A category with text 0 and graph > 0 (invented content) stays present and
is penalised as before. If no category with positive weight is present the result is flagged `TGF_defined = false` (value stays 1.0 for old callers); the
sentence-level helper returns None. Renormalisation happens only when a category with positive weight is absent, so every set where all categories are present
is untouched. Corpus numbers stay micro-aggregated (counts summed first); sentence scores are for diagnostics and per-sentence comparison with Smatch, never averaged into a corpus number.
No smoothing (pseudo-counts) is added: at sentence level a zero is a real result, and corpus scores are computed from summed counts.

Acceptance (all must hold, else revert):
- S1 `core.json` and `core_r11.json` (datasets, differences, damage, criteria) are identical before and after, for rules 1.0 and 1.1.
- S2 unit tests: a sentence with only an event gives TGF equal to its event F; empty text and graph gives undefined; invented negation on a sentence with a verb gives a low but defined value; existing tests still pass.
- S3 the 17 Gemini dev outputs: report TGF-core with renormalisation beside the old value (same counts; only the weights change).

### 01f result (2026-12-11; rule above not changed): adopted
- **S1 holds.** `core.json` and `core_r11.json` are identical before and after except for the new `TGF_defined` flag (rules 1.0 and 1.1).
- **S2 holds.** 16 tests pass, including the new `test_self_adapting_weights` (event-only sentence = its event F; empty sentence undefined; invented negation defined and low; weights untouched when everything is present or only the zero-weight SAY is absent).
- **S3.** 17 Gemini dev outputs (`gemini-3.6-flash`, `ours-5`): gold TGF-core 0.932 -> 0.910 (negation absent on both sides, so it now drops out; 0.910 is the plain mean of the three present categories). Gemini 0.024 unchanged: its 2 invented negations keep the category present with F = 0. Sentence level (new): 6 sentences score 1.0, 1 undefined (nothing to judge), 3 unreadable graphs score 0.0 or about 0.
- Limits: sentence-level TGF takes few distinct values (1 to 3 anchors per category), so it is for diagnostics and sentence-by-sentence comparison with Smatch, never averaged into a corpus number; the 1e-6 floor on a zero F is still arbitrary.

## 01g REL: relation fidelity (rule written 2026-12-11/12 BEFORE the code)
Question: can TGF see whether the things it finds are connected the way the text connects them (the part TGF-core is blind to: ROLE-swap, REWIRE)?
Not a new score yet: a separate COMPONENT beside TGF-core, so nothing already reported changes.

Definition (`evaluation/tgf/relations.py`), reference-free, same for every system and dataset:
- Words are `text.split()` (1-indexed, the release convention). Node-to-word alignment is ALWAYS computed by the rule-based aligner (`pipeline/aligner.align`),
  never taken from a dataset, so every graph is treated alike; its error is a ceiling that gold graphs show too.
- Text side: spaCy dependency pairs between content words (NOUN PROPN PRON NUM VERB ADJ): subject, passive subject, object, oblique (head -prep-> pobj,
  incl. passive agent), clausal complement (ccomp xcomp advcl), modifier (amod poss nummod), conjunct (conj).
- Graph side: edges between two instance nodes (inverse roles `-of` flipped; name nodes and attribute constants skipped).
- **REL-link (formalism-free, ignores role labels):** recall R = text pairs whose two words are both aligned to nodes at graph distance 1 or 2 (distance 2 allows
  a coordination or reifying node in between); a pair with an unaligned end counts as missed. Support S = graph edges whose two ends are both aligned and whose words
  are within distance 2 in the dependency tree; edges with an unaligned end are not judged (their number is reported). F = 2RS/(R+S+EPS); absent on both sides = category absent.
- **REL-role (profile-dependent, optional; PropBank/UMR profile):** among recalled subject/passive-subject/object pairs with a direct edge, the share whose label is allowed:
  object -> any ARGn except ARG0; passive subject -> any ARGn except ARG0; subject of a verb that also has an object -> ARG0 only; other subjects -> any ARGn.
  A profile for another formalism supplies its own table, or none (then only REL-link is reported).
- Counts per sentence are summed first (micro), like TGF; sentence and document values are diagnostics only.

Acceptance tests (all on T-ours, then repeated on T-release; if one fails the component is not adopted):
- R1 invariance: RENAME-vars and REORDER change REL-link by at most 0.005 in absolute value (the aligner may use order; exactly 0 is not demanded and the deviation is reported).
- R2 REWIRE at 25 % lowers REL-link F with a document-bootstrap interval above 0; ROLE-swap at 25 % lowers REL-role with an interval above 0 and leaves REL-link within 0.005.
- R3 word-list adversary (`wordlist.cheap`, `wordlist.oracle`) scores REL-link F at least 0.2 below the gold of the same sentences (it has no real edges).
- R4 gold of T-ours vs T-release and the stored v2 adapter parse: report all; no threshold (the gold value is the aligner/parser ceiling).
- R5 per-sentence Spearman of REL-link F with Smatch on the 311 stored predictions: report; useful only if clearly positive but below 0.9 (otherwise it adds nothing or measures nothing).
- Not tested here, stated as open: accuracy of aligner and parser on a hand-checked sample; AMR or other formalism profile; human ratings.

### 01g result (2026-12-12; rule above not changed): REL is NOT adopted as written
Run time of the whole experiment: 15 seconds (aligner + parser + 311 + 61 sentences, 8 operators x 2 severities). Files: `rel.json`, `rel.md`.
- **R1 invariance: fails strictly.** T-ours RENAME-vars 0.000, REORDER 0.001; T-release REORDER 0.002 at 25 % but **0.013 at 50 %** (limit 0.005; the aligner depends on order).
- **R2: partly.** T-ours: ROLE-swap role-agreement drop 0.085 [0.056, 0.129] with REL-link unchanged (0.0); REWIRE link drop 0.010 [0.005, 0.016] (small). T-release: REWIRE [0.002, 0.019]; **ROLE-swap [0.000, 0.152] does not have an interval above 0** (29 eligible sentences).
- **R3 holds.** Word list link F 0.250 (T-ours) and 0.252 (T-release) against gold 0.672 and 0.591: the word list has no real edges, as intended.
- **R4 (reported).** Gold REL-link F 0.672 (R 0.629, S 0.720) on T-ours, 0.591 on T-release; role agreement 0.987 and 0.946. v2 adapter parse: link 0.668, role 0.990 (gold-like).
- **R5 weak:** per-sentence Spearman of REL-link F with Smatch on the 311 stored parses is 0.175.
- **Other operators:** EVT-del 25 % link drop 0.029 [0.024, 0.035]; NAME-del 0.006; NEG-drop and ASPECT-chg exactly 0 (correct: not relations).
- **Exploratory diagnostic (not part of the rule): why the gold ceiling is only 0.67.** Replacing the rule aligner by the dataset's reviewed alignments (mapped from its tokens to whitespace words)
  raises gold link F from 0.672 to 0.745 (R 0.629 -> 0.737). So roughly half of the missing recall is aligner error and the rest is parser and mapping (recall by kind with dataset alignments:
  clause 0.84, obj 0.80, obl 0.75, subj 0.69, mod 0.67, conj 0.74, subjpass 0.74). A ceiling of 0.67-0.75 leaves little room for damage: REWIRE at 25 % moves it by 0.01.
- Reading: REL-role (coarse role agreement, ceiling 0.99) detects role swaps and is worth keeping as a component idea; REL-link as defined mostly measures aligner and parser error. Any redesign
  (for example judging only edges and pairs whose ends are aligned, so it measures misconnection and leaves omissions to the anchors) is a NEW rule, written first, and exploratory since both sets have now been seen.

## 01h Negation rules 1.2 (rule written 2026-12-12 BEFORE the code; exploratory: designed after reading unsupported negations of v2 and release gold)
Problem found by reading 12 v2 and 10 release sentences whose graph has a negation the text side does not count: unsupported graph negations are 29 of 465 (6.2 %) in v2 and 20 of 96 (20.8 %) in release gold (rules 1.1).
Two text-side gaps, not graph errors: (a) ONE cue negating several coordinated items ("don't scam or cheat", "never break promises or lie", "isn't too small or too big", "without compromising quality or overspending"):
the graph negates each conjunct and the text side counts one; (b) cues not recognised: "rather than", "instead of", "far from", forms ending in n't that the tagger does not split ("havn't"), and apostrophe-less contractions (dont, cant, wont, isnt, arent, wasnt, werent, doesnt, didnt, hasnt, hadnt, wouldnt, couldnt, shouldnt, mustnt, havnt).
Not changed (convention, listed as a limit): lexical negation by affix ("unedited", "guilelessness").
Rules 1.2 = rules 1.1 plus: the cues of (b) count as negation cues (the two-word phrases once, at their first word, not inside a title); and for every cue, one extra negation anchor per conjunct of the item it scopes over
(conjuncts of the cue's head, of that head's acomp/attr/xcomp/dobj/pobj children; for a preposition cue such as "without", conjuncts of its pobj). Rules 1.0 and 1.1 stay reproducible byte for byte.

Acceptance (all must hold on BOTH v2 and release gold, else 1.2 is not adopted):
- N1 regression: `core.json` and `core_r11.json` identical to before (rules 1.0 / 1.1).
- N2 the share of unsupported graph negations falls (v2 below 6.2 %, release below 20.8 %).
- N3 text-negation recall (recalled / text anchors) falls by at most 0.02 (v2 0.930, release 0.835): guards against false new text cues.
- N4 `NEG-drop` still detected on T-ours at 25 % (interval above 0) under rules 1.2.
- N5 held-out: the same two quantities on the 195 shared-task gold sentences, reported (not used for design).

## 01i Number rules 1.3 (rule written 2026-12-13 BEFORE the code; EXPLORATORY: designed after reading the NUM misses of v2 and release gold, `02_tgf_on_data/number_misses.py`)
Problem found: of 314 text numbers v2 does not carry as a number, 120 are the word "one" (mostly "no one", "this one", "Division One", "one of the ..."), about 85 are digits inside names or titles (the graph has them inside a quoted name), and the rest are mostly "twenty - one" style hyphen forms and real omissions (about 40-60 numbers nowhere in the graph).
Rules 1.3 = rules 1.1 plus, on the TEXT side only:
(a) the word "one" counts as a number only when the parser labels it `nummod` (a quantity modifier of a noun: "one man", "a one-way ticket");
(b) a number token inside a named entity (spaCy type PERSON, ORG, GPE, LOC, FAC, PRODUCT, EVENT, WORK_OF_ART, NORP, LAW, LANGUAGE) is not counted: the NAME category already holds it;
(c) "twenty - one" (tens word, hyphen, unit word 1-9) counts once as 21 (tens plus unit).
Real omissions are NOT hidden by these rules: they stay in the recall of every other number. Rules 1.0 and 1.1 stay reproducible byte for byte; the graph side is unchanged.

Prediction (written first): P1 NUM recall (found / text numbers) rises on v2 by at least 0.05 and on release gold by less than on v2 (v2 had more of these cases); P2 the v2 minus release difference of TGF-core stays above 0 (interval); P3 NUM-del is still detected on T-ours at 25 % (drop interval above 0).
Acceptance: N1 `core.json` / `core_r11.json` unchanged (rules 1.0 / 1.1, test `test_operators.py`); P1 to P3 hold. If any fails, 1.3 is not adopted. Because it is exploratory and applies to both sets equally, it is reported as a sensitivity analysis beside rules 1.1, not as a replacement, unless a held-out set agrees.

### 01i result (2026-12-13; rule above not changed): rules 1.3 NOT adopted by the pre-written rule; reported as a sensitivity analysis
File: `num13.json` (script `num13.py`). Rules 1.0 / 1.1 untouched (16 tests pass).
| | rules 1.1 | rules 1.3 |
|---|---|---|
| v2 TGF-core | 0.898 {0.887, 0.908} | 0.904 {0.895, 0.913} |
| v2 NUM recall / support / F | 0.808 / 0.847 / 0.827 | 0.867 / 0.832 / 0.849 |
| release gold TGF-core | 0.844 {0.799, 0.869} | 0.843 {0.799, 0.869} |
| release gold NUM recall / support / F | 0.866 / 0.840 / 0.853 | 0.927 / 0.779 / 0.846 |
| v2 minus release (document bootstrap) | [0.026, 0.103] | [0.032, 0.108] |
- P1 first part holds (v2 recall +0.059, at least 0.05). **P1 second part fails**: release recall rises by 0.061, slightly MORE than v2's 0.059 (prediction: less).
- P2 holds. **P3 not shown**: NUM-del on T-ours at 25 % has drop 0.010 with interval [0.000, 0.018] (lower end not above 0; at 50 % [0.017, 0.047]).
- Effect: the gap in numbers closes (v2 0.849 vs release 0.846) and the TGF-core conclusion does not change (difference stays above 0). Support falls on both sets because graph numbers stay while text anchors are removed (graph 1,556 numbers, text 1,632 -> 1,493 on v2).
- Reading: the "one" and in-name cases were extractor noise, as diagnosed, and removing them lifts v2 more than release in TGF; but the rule as pre-registered is not met, so rules 1.1 stay the headline.

## 01j Rules 2.0: a TIME category (dates, times, years, ranges) beside NUM (rule written 2026-12-13 BEFORE the code; EXPLORATORY: designed after reading the NUM misses; reported as a variant, the headline stays TGF-core with rules 1.1)
Why: in rules 1.1 quantities and dates share NUM, which makes false misses ("9 p.m." in the text against `:time "21:00"` in the graph; "1956-58" read as 58; years and days counted as quantities). Rules 2.0 splits them and is format-general (any graph with a date-entity or equivalent node can be read the same way).
Rules 2.0 = rules 1.3 (NUM) plus:
- **New category `TIME`**, appended after SAY in `CATS` only under rules 2.0. Anchors are typed strings so that a value only matches its own kind: `Y:2021` year, `M:5` month, `D:5` day of month, `W:thursday` weekday, `T:21:00` clock time.
- **Graph side:** attributes of a `date-entity` node: `:year` -> Y, `:month` -> M (number or name), `:day` -> D, `:time` -> T (normalised to 24-hour HH:MM; "9:00 pm" -> 21:00), `:weekday` child concept -> W. These attributes no longer count in NUM. Attributes of other nodes (`:quant`, `:value`) stay in NUM.
- **Text side** (spaCy tokens; only conservative cases, so durations stay quantities):
  year = 4-digit token 1000-2100 inside a DATE entity and not followed by a unit word (year, years, day, ...); range tail = 2-digit token after "-" whose previous token is such a year ("1956-58" -> Y:1956, Y:1958);
  month = month name (for "may" and "march" only when next to a number); day = integer 1-31 or ordinal ("5th") adjacent to a month name (a gap of "of", "the" or "," allowed);
  weekday = weekday name; clock time = a number "H", "H.MM" or "H:MM" followed by am/pm/a.m./p.m. (converted to 24 hours), or a 4-digit token followed by UTC, GMT or a US time-zone code (HHMM -> HH:MM).
  Tokens used as TIME anchors do not also count in NUM.
- **NUM fixes inside 2.0:** a float rounding error in joined scales ("4.1 million") and the missing scale word "trillion".
- Matching: multiset intersection of equal strings, as NUM. Weights for the variant: equal over NAME, NUM, NEG, EVT, TIME (0.2 each), SAY 0 ("TGF-core+T"); self-adapting weights apply as always. Rules 1.0 and 1.1 stay byte for byte.

Predictions (written first): T1 TIME anchors exist in at least 100 text anchors for v2 and at least 20 for release gold; T2 TIME F is at least 0.75 on both sets (the extractor is conservative, so a lower F would mean the graph misses dates or the extractor is wrong); T3 v2 NUM F rises relative to rules 1.1 (0.827) and release NUM F does not fall below 0.80; T4 TGF-core+T of v2 minus release gold stays above 0 (document bootstrap); T5 the sample check: of 30 random TIME misses of v2 that I read, at most 10 are annotation omissions (the rest are extractor limits or conventions). Acceptance for reporting as a variant: N1 rules 1.0/1.1 outputs unchanged and the 16 tests pass; T1-T3 hold. Adoption into the headline would need a held-out set (the 195 shared-task gold sentences) to agree.

### 01j result (2026-12-13; rule above not changed): rules 2.0 NOT accepted as a variant by its own acceptance rule (T1 and T3 fail); reported as exploratory
Files: `time20.json` (script `time20.py`, includes the 30-miss sample). Check N1: rules 1.0, 1.1 and 1.2 give identical text and graph anchors to the code before the change on 1,914 sentences; 16 tests pass.
| | rules 1.1 TGF-core | rules 2.0, 4 categories | rules 2.0, TGF-core+T (5 x 0.2) |
|---|---|---|---|
| v2 | 0.898 {0.887, 0.908} | 0.885 {0.873, 0.894} | 0.896 {0.885, 0.905} |
| release gold | 0.844 {0.799, 0.869} | 0.839 {0.796, 0.865} | 0.855 {0.805, 0.885} |
| v2 minus release | [0.026, 0.103] | [0.016, 0.089] | [0.008, 0.095] |
Per category F under 2.0 (anchors text/graph): v2 NUM 0.778 (831/899), TIME 0.942 (958/972); release NUM 0.830 (102/122), TIME 0.923 (19/20).
- T1: v2 958 TIME text anchors (needs 100) holds; release **19, one short of 20: fails**. T2: TIME F 0.942 and 0.923 (needs 0.75): holds. **T3: fails**, v2 NUM F falls from 0.827 to 0.778 (release 0.830, holds its limit of 0.80). T4: holds (intervals above 0). T5: holds on the clear cases (below).
- T5, my reading of the 30 sampled v2 TIME misses (graph lacks a text TIME anchor): about 19 are extractor limits (years inside citations "42 U.S.C. 1983", gun model names "Model 1822", street numbers "1119-1121 Elmwood", a song "3 AM", a distance "2100m", a race name); 5 clear annotation omissions or errors ("In 2007" absent, "2022", "2015", "2010" absent, "8:40 p.m." written 08:40); 6 ambiguous (4-digit local times "1905 local time", "1954-55" with only the first year, census years). Annotation omissions: 5 clear, at most 11 with every ambiguous one counted.
- Reading: dates are annotated accurately in v2 (F 0.94) and were easy anchors that raised the old NUM; with quantities alone, v2 NUM F is 0.778 against 0.830 for the release gold (not tested for significance), so quantities proper are a real weaker point of v2, not only an extractor artefact. The extractor's main TIME weakness is 4-digit numbers that spaCy tags DATE inside citations, model names and addresses (a precision rule such as "not after U.S.C., Model, or inside an address" would be a new pre-registered rule 2.1).
- TGF-core+T narrows the gap to the release (0.008 lower end) because the release gets an easy new category with only 19 anchors: a reason not to adopt it into the headline.

## 01k Relation markers: can a reference-free check see relation LABELS? (exploration, 2026-12-13; NOT a metric yet; no decision rule; the user asked to explore how to measure what is not content)
Idea: a closed set of discourse cues in the text implies a relation label in the graph without needing alignments or a parser of relations: because / due to -> `:cause`; if / unless -> `:condition`; although / though / despite -> `:concession`; in order to / so that -> `:purpose`; when / while / after / before / until / once -> `:temporal`. Per relation: recall = share of text cue occurrences matched by a graph relation of that label (counted per sentence, min of the two counts); support = share of graph relations of that label that have a cue in the text. Cue tokens are counted only when spaCy labels them `mark`, `prep`, `advmod` or `pcomp` (not as a noun or other use).
Questions: (1) how large are the counts on v3 and on the release gold (is there enough to be a category)? (2) does relabelling edges (`:cause` to `:purpose`, `:condition` to `:concession`, `:purpose` to `:manner`, at 25 % and 50 % of the edges of that label) drop this check while TGF-core stays exactly the same (it should)? (3) what do the unsupported graph relations look like (a relation without a cue is legitimate: "The reason: ...")? Reported as exploratory; any score built on it needs its own rule written before.

### 01k result (2026-12-13; exploratory, nothing adopted)
File `rel_markers.json` (script `rel_markers.py`). Cue counts, recall (text cue matched by a graph relation of that label) and support (graph relations of that label with a cue in the text):
| relation | v3 cues | v3 recall | v3 support | release cues | release recall |
|---|---|---|---|---|---|
| :cause | 88 | 0.943 | 0.269 | 13 | 0.231 |
| :condition | 125 | 0.760 | 0.754 | 15 | 0.467 |
| :concession | 77 | 0.948 | 0.745 | 7 | 0.571 |
| :purpose (in order to, so that, infinitive "to") | 280 | 0.743 | 0.392 | 11 | 0.636 |
| :temporal | 673 | 0.899 | 0.280 | 42 | 0.738 |
- Relabelling a share of the edges of one label (`:cause` to `:purpose`, `:condition` to `:concession`, `:purpose` to `:manner`) lowers recall of that label clearly: cause 0.943 to 0.659 (25 %) and 0.420 (50 %); condition 0.760 to 0.592 and 0.328; purpose 0.743 to 0.571 and 0.379. Support does not move. TGF-core is unchanged by such relabelling by construction (no anchor changes); I did not run it.
- v2 adapter parse against gold on T-ours (311 sentences, very small counts: cause 6 cues, condition 12, concession 4, purpose 26, temporal 47): recall gold vs parser cause 1.0 / 1.0, condition 0.833 / 0.750, concession 1.0 / 0.75, purpose 0.923 / 0.885, temporal 0.936 / 0.894. Differences of this size are 1-3 sentences and not significant.
- Reading: the marker check sees relation-label changes that TGF-core cannot see and costs nothing (no alignments, no parser of relations). Limits: only 5 relation families, about 1,240 cue occurrences in v3; support is low because many relations are legitimately expressed without these cues, so only recall is usable as a score; the release gold has few cues (7-42 per relation) and lower recall, which may be annotation style and needs intervals before any statement. Not covered: participant roles (ARG0/ARG1), `:manner`, `:place`, attachment.

### 01k-b result (2026-12-13; `rel_markers_compare.py`, exploratory): the comparison is mostly label convention, so a general version needs a label map per formalism
Recall of the cue check with Wilson 95 % intervals (approximate; occurrences of one document are not independent). Relation edges only (`:cause`, ...):
| relation | v3 | release gold (native) | release auto-converted from AMR (5,000 sampled) |
|---|---|---|---|
| :cause | 0.943 [0.874, 0.975] (88) | 0.231 [0.082, 0.503] (13) | 0.042 [0.007, 0.202] (24) |
| :condition | 0.760 [0.678, 0.826] (125) | 0.467 [0.248, 0.699] (15) | 0.495 [0.397, 0.593] (97) |
| :concession | 0.948 [0.874, 0.980] (77) | 0.571 [0.250, 0.842] (7) | 0.300 [0.145, 0.519] (20) |
| :purpose | 0.743 [0.689, 0.791] (280) | 0.636 [0.354, 0.848] (11) | 0.536 [0.420, 0.649] (69) |
| :temporal | 0.899 [0.874, 0.920] (673) | 0.738 [0.589, 0.847] (42) | 0.726 [0.637, 0.799] (113) |
Counting the AMR-style way of writing the same relation as a match too (concept `cause-01` or `result-01` for cause, `have-condition-91`, `have-concession-91`, `purpose-01`; unchanged for v3): AMR-converted cause 0.833 [0.641, 0.933], condition 0.598 [0.498, 0.690], concession 0.800 [0.584, 0.919], purpose 0.536; release gold cause 0.231, condition 0.533, concession 0.857 [0.487, 0.974], purpose 0.636.
- Reading: most of the gap to the AMR-converted graphs is a LABEL CONVENTION (the same relation written as a concept instead of an edge), not missing relations. Against the native release gold the counts are too small to separate three of the five relations (condition, concession, purpose overlap); only cause and temporal separate from v3 on edges alone, and cause (13 cues) is still low after the alternative labels. Being higher on this check says our label conventions match the cue table (written from UMR's own labels), not that our annotation is better; adoption should rest on validity (detects relabelling, stable, enough counts), not on who scores higher.

## 01l Label robustness: can the release and our dataset be compared when they name things differently? (rule and predictions written 2026-12-13 BEFORE the code)
Facts found (per 1,000 sentences, release gold / v3): `:reason` 55.6 / 0 (ours writes `:cause` 70.8 / 24.2 in the release), `:poss` 50.7 / 0 (ours `:possessor` 333 / 48), `:wiki` 580 / 0, `:li` and `:list-item` differ, release-only labels `:quote`, `:modal-predicate`, `:instrument-of`, inverse forms `:reason-of`, `:purpose-of`, `:concession-of`.
Changes (library, `evaluation/tgf`): (a) every relation family also accepts its inverse form (`:purpose-of`); (b) a profile `umr-release` adds `:reason` (and `:reason-of`) to the cause family; the detector returns `umr-release` for UMR-layout graphs where `:wiki` appears in at least 5 % of the graphs; (c) `labels.py` converts a graph between the two conventions (`:reason` to `:cause`, `:poss` to `:possessor`, `:destination` to `:goal`, `:list-item` to `:li`, drop `:wiki`; and back).
Predictions: P1 TGF-core of the release gold changes by at most 0.002 when its graphs are converted to our labels, and of v3 by at most 0.002 when converted to the release labels (the core categories do not read these labels); P2 the release cause recall of the cue check rises from 0.231 to at least 0.45 with the `umr-release` profile; P3 the document-bootstrap interval of v3 minus release in TGF-core keeps its sign (above 0) in both label worlds, and its endpoints move by at most 0.01. If P1 fails, the labels that matter are named.

### 01l result (2026-12-13; rule above not changed): all three predictions hold
File `label_robustness.json` (script `label_robustness.py`). Rules 1.1, document bootstrap.
| | TGF-core | names / numbers / negations / events (F) |
|---|---|---|
| release gold, release labels (raw) | 0.844 {0.799, 0.869} | .880 / .853 / .813 / .834 |
| release gold converted to our labels | 0.844 {0.799, 0.869} | identical |
| v3, our labels (raw) | 0.898 {0.887, 0.907} | .929 / .824 / .934 / .908 |
| v3 converted to release labels | 0.898 {0.887, 0.907} | identical |
- P1 holds exactly (no change at three decimals in either direction). P3 holds: v3 minus release is [0.025, 0.103] in our labels, in the release labels and in the mixed comparison used before: the core comparison does not depend on the label convention.
- P2 holds: release cause recall of the cue check goes from 0.231 [0.082, 0.503] (profile `umr`) to **0.846 [0.578, 0.957]** with the profile `umr-release` (`:reason` is its cause label); v3 is 0.943 [0.874, 0.975], so the two intervals now overlap. The earlier gap on `:cause` (01k-b) was a label artefact. Condition, concession, purpose and temporal are unchanged (0.533, 0.571, 0.636, 0.738; counts 7-42).
- Reading: for TGF-core and the relation-cue check the release and our dataset can be compared on equal terms once the profile is chosen per dataset (`detect_format` picks `umr-release` from `:wiki`). What is not covered: labels that carry content the core does not read (for example `:quote`, `:modal-predicate`, `:instrument-of` have no counterpart in ours) and any property that depends on a convention rather than on a label name (aspect values, where a modal is written).

## 01m Preview of TGF-R (relations and arguments) beside TGF-C (content), v3 against the UMR release gold (2026-12-13; EXPLORATORY PREVIEW, no decision rule, nothing adopted)
Naming agreed with the user: TGF-C is the content score (TGF-core: names, numbers, negations, events); TGF-R is the relation score, kept separate; how to combine them is left open.
TGF-R preview components, both datasets scored with their OWN gold alignments (word spans per node; v3 `tokens`+`alignment`, release `Words:`+`# alignment`), spaCy dependencies over the same words, no rule aligner:
(1) LINK: content-word dependency pairs of the text realised as a graph edge or a path of at most two edges between the aligned nodes (recall), and graph edges whose aligned words are within tree distance two (support);
(2) ARG: the same restricted to argument dependencies (subject, passive subject, object, clausal complement) for recall, and to `:ARGn` edges for support, so it is the argument-extraction part;
(3) ROLE: for subject/object arcs matched by an `:ARGn` edge, whether the label is plausible (a subject of a verb with an object is `:ARG0`, a passive subject or object is not `:ARG0`); coarse by design.
Known limits stated before running: spaCy misparses some structures (quotation inversion "replied Sarah"), pronoun nodes are often unaligned, implicit arguments and coordination edges have no syntactic arc, so a ceiling below 1 is expected (earlier gold ceiling 0.67 with the rule aligner, 0.745 with dataset alignments on T-ours).

### 01m result (2026-12-13; exploratory preview, nothing adopted): on relations v3 and the release gold are equal where both can be judged; the release is only low because it aligns fewer words
File `tgf_r_preview.json` (script `tgf_r_preview.py`). Document-bootstrap intervals; each set uses its own alignments. v3: 4,362 sentences; release gold: 410 (4 graphs unreadable by the alignment parser).
| | v3 | release gold |
|---|---|---|
| text dependency pairs / argument pairs | 32,789 / 13,699 | 2,159 / 955 |
| share of pairs whose two words both have an aligned node (coverage) | 0.831 [0.821, 0.842] | **0.439 [0.207, 0.570]** |
| LINK recall, all pairs | 0.758 [0.745, 0.772] | 0.399 [0.186, 0.519] |
| LINK recall, aligned pairs only | 0.912 [0.902, 0.920] | 0.909 [0.881, 0.941] |
| ARG recall, aligned pairs only | 0.954 [0.948, 0.960] | 0.957 [0.922, 0.989] |
| LINK support | 0.808 [0.802, 0.815] | 0.832 [0.774, 0.875] |
| ARG support (:ARGn edges) | 0.783 [0.774, 0.793] | 0.820 [0.745, 0.869] |
| ROLE plausibility | 0.972 [0.967, 0.976] | 0.987 [0.978, 1.000] |
- The raw recall of the release is low because less than half of its word pairs have both words aligned to a node (the validator also reports 2,870 missing alignments per 1,000 sentences); recall over aligned pairs is the same as v3 (0.909 vs 0.912; arguments 0.957 vs 0.954). Support and role plausibility are slightly higher for the release, with overlapping intervals.
- Reading: with this crude check the two datasets are not separated on relations; v3's advantage is in content (TGF-C 0.898 vs 0.844) and in alignment coverage and validator conformance, not in attachment of arguments. The checks are coarse (spaCy dependencies, ceiling below 1: implicit arguments, coordination, pronoun nodes, quotation inversion), so equal does not mean equal quality, and only a human reading of relations can say more. Any single TGF-R score would need to treat unaligned pairs explicitly (report coverage, score recall on aligned pairs) or it measures the alignments, not the relations.

## 01n NUM rewritten as a deterministic library module (rules 3.0), written 2026-12-13 BEFORE the code (request of the dataset session, approved by the user: "todo con regex, libreria profesional")
Why: NUM F is 0.824 on v3 and 0.767 on the expansion, and a hand check of 14 expansion misses found only ~4 real (dataset session); my own check of 62 v2 candidates found 5-10 real (01g). The score is measuring the matcher. Rules 1.3 and 2.0 tried to fix this with spaCy and were not adopted (F rose for every dataset alike, which proves nothing). **This time the acceptance criterion is the PRECISION of what is still reported missing, not the F.**
Design (module `evaluation/tgf/numbers.py`, no spaCy, no model, only regex and a number-word parser; the old scorer stays and `set_rules("3.0")` selects the new one):
1. **Normaliser** applied to both sides: `1,000` -> 1000; `1.5 million` -> 1500000 (and the unscaled `1.5` is also accepted, because a graph may keep `:quant 1.5 :scale million`); `three or four hundred billion` -> 300e9 and 400e9 (plus unscaled 300, 400); number words and hyphenated compounds (`twenty-one`); `50%` and `50 percent` -> 50; ranges `1954-55`, `10-15` -> both ends; clock `8:40`, `9 p.m.` -> `T08:40`/`T21:00`, same on the graph side for `:time`; `half` -> 0.5, `a couple (of)` -> 2 (C34 note); negatives.
2. **Required and optional mentions.** A text mention is *required* unless a named rule excludes it. An excluded mention is not a miss when unmatched, but when the graph does hold its value it is matched (so its graph value is not counted against support). Rules, each reported by name: `one_as_determiner` (`the/that/this/which/no/each/any/another one`, `one another`, `one day`, `one who/else`, `one of`), `compound_modifier` (`six-sided`, `150-year-old`, `1-trees`), `section_or_list_marker` (`Section 4.1`, `Fig. 3`, `Eq. (2)`, `Table 2`, leading `1.1 Title`, `(a)`), `inside_name` (digit/alnum token next to a capitalised word or all-caps: `Group 5`, `T2K`, `Op. 11`, `BFM TV 2007`), `inside_citation` (`et al. 2019`, `[3]`, `(Smith, 2019)`), `lexical_number` (`dozens`, `hundreds of`, `thousands of`), `ordinal_or_fraction` (optional by design: `first` is mostly adverbial, ordinal and fraction values exist only when the graph writes them).
3. **Graph side:** every numeric attribute that is not an aspect/polarity/mode/reference value, with `:value` of ordinal-entity and the date fields counted (rules 1.1 dropped the ordinal value; here the ordinal is an optional text mention, so it is symmetric); `:month`, `:weekday`, `:decade` stay uncounted as in 1.1.
4. **No alignment in the score.** Alignments exist for v3 and the expansion, only partly for the release and not for parser outputs or AMR, so using them in the score would reward having them. They are used ONLY by the audit (`audit()` returns per mention one of `covered_by_value`, `excluded(rule)`, `covered_by_alignment` (the aligned node carries a different numeric value), `missing`), never in F.
5. Counts: t = required mentions, r = required matched, g = graph values, s = graph values matched by a required OR an optional mention; R, S, F as before.
Pre-registered predictions (nothing run yet):
- **P1 (acceptance).** I hand-label 100 random sentences of "missing" under rules 3.0 (50 from v3, 50 from the expansion, seed 0, drawn after the rules are frozen) as real miss / metric error. Precision of "missing" >= 0.80. For comparison I label 60 under rules 1.1 (30+30, same seed). Expected 1.1 precision <= 0.40. If P1 fails, rules 3.0 are not the headline and the remaining error classes are listed.
- **P2.** NUM F rises on v3, the expansion and the release gold. A rise alone proves nothing; what counts is P1. I also predict the v3-minus-release NUM gap does not change sign.
- **P3.** Alignments add little: on v3, mentions that are `covered_by_alignment` but not by value are < 5% of mentions.
- **P4.** NUM on the 3 parser outputs (T-ours) still does not separate them beyond their intervals.
- Forking path stated: the rules were written after reading the dataset session's 14 cases, my 62-sentence v2 check and the 1.3/2.0 failures, so the labelled sample is the only fair test and it is drawn after freezing. One reader (me) labels it, so it is a single-reader judgement, not ground truth; a second reader would be better.

### 01n result (2026-12-13): rules 3.0 make NUM read the data instead of the matcher; P1 NOT met (0.75, target 0.80); NOT adopted as the headline yet
Module `evaluation/tgf/numbers.py` (regex and a number-word grammar, no model), 16 tests in `test_numbers.py`, runs `02_tgf_on_data/num30_compare.py` and `num30_sample.py`, data frozen in a snapshot (sha256 of the expansion file `a9d3632a…`, v3 file `a9a54e1f…`; the expansion is edited by another session, so every round read the same copy). All labels are mine, ONE reader, so they are a single-reader judgement and not ground truth. Label files: `results/2026-12-10/02_tgf_on_data/num30_labels_*.json`.
**P1 (precision of what is still reported missing), by round.** "Real" = the text states a quantity, date, time or measure that the guidelines require and the graph does not carry.
| round | rules | design | v3 real/n | expansion real/n | pooled |
|---|---|---|---|---|---|
| before | 1.1 (spaCy extractor) | 30+30 random | 4/30 | 0/29 | **0.07** (4/59) |
| 1 | first 3.0 | 50+50 random | 7/50 | 8/48 | 0.15 (15/98) |
| 2 | + round-1 classes | all of v3 + 60 random | 10/16 | 26/60 | 0.47 |
| 3 | + round-2 classes | census (all misses) | 10/14 | 35/55 | 0.65 (45/69) |
| 4 (final recall rules) | + round-3 classes | census | 10/11 | 35/49 | **0.75** (45/60), Wilson 95% [0.63, 0.84] |
- P1 fails on the point estimate (0.75 < 0.80), the interval contains 0.80. It is also NOT an independent test: each round's rules came from the previous round's errors and the later censuses contain many of the same sentences. What it does show is the size of the effect: from 7% to 75% real among the reported misses.
- What is left as "missing" is mostly real: `two best friends`, `the two countries`, `five songs`, `a couple of conventions` that the graph does not carry (v3: 10 real of 11). The remaining metric errors: algebra notation, an elided list ("twenty hundred one, two, three"), OCR garbage, frequencies and codes ("670B"), idiomatic "one" ("just one example").
- Version history kept: `*_round1.json … *_round3.json`, `*_r4pre.json`, `*_final1.json`.
**Scores (NUM F, document bootstrap, same snapshot).**
| set | rules 1.1 | rules 3.0 |
|---|---|---|
| v3 (4,362) | 0.824 [0.794, 0.849] | **0.976** [0.965, 0.984] (R 0.976, S 0.975) |
| expansion (15,916) | 0.770 [0.741, 0.794] | **0.955** [0.946, 0.963] |
| release gold, deduplicated (414) | 0.853 [0.768, 0.905] | **0.949** [0.906, 0.969] |
| release gold, duplicates kept (627) | 0.880 [0.809, 0.923] | 0.947 [0.912, 0.964] |
- **The direction of the v3-release comparison changed:** under 1.1 the release was higher on NUM (0.853 vs 0.824); under 3.0 v3 is higher (0.976 vs 0.949) but the intervals overlap, so NUM does not separate the two datasets.
- **A bias was found and fixed.** The first release run gave 0.928 and only 3 of its 7 misses were real: the release text is whitespace-tokenised ("30 - day", "1 .", "I 'm") and the rules assumed natural spacing, so they fired on ours and not on the release. `detokenize()` now undoes that when the text looks tokenised (natural text is returned unchanged; v3 and expansion counts were identical before and after). With it the release has 3 misses, all real ("more than eight months", "I'm 18", "a couple of examples"), and F 0.949. A residual risk of the same kind may remain in places not looked at; the release was checked only through its 7 and then 3 misses.
- **S side (graph values the text does not account for), 30+30 random, before the 4b fixes:** about 45% (27 of 60) are graph-side (the graph repeats a value or derives one the text states once: `:quant 1` twice for one "every day", `8` as 24-16); the rest were things the metric could read, now handled (leading-dot decimals `.344`, ratios `7/10`, numeric dates `2/4/1867`, `a year and a half`, `thousands`, `a mile`, `both`/`once`, verse and decade expansions, `63M`, the bug that read "a second yellow card" as a time unit). S went from 0.924 to 0.975 on v3 with them.
- **Design decisions that matter for fairness:** alignments are not in the score (only in the audit); bare "one"/"zero" are optional unless next to a measure word or a quantity modifier; ordinals, fractions, scores, ranges and references are optional (matched if the graph has them, never a miss); repeated years/large numbers count once.
- **Not adopted as the headline:** the default of `set_rules` stays 1.1, so every published number is unchanged. 3.0 is available as `set_rules("3.0")` and reported next to 1.1. Decision for the owner of the project: make 3.0 the NUM of TGF-C v2.
- Not done: the same treatment for NEG and NAME; a second reader for the labels; running the full TGF-C (all four categories) with 3.0.

## 01o NUM split into QUANT and TIME (rules 3.1), written 2026-12-13 BEFORE the code (request of the user: "todo temporal... separar quant y temporal", not years from clocks)
Why: after 01n about 40% of what NUM counts is temporal (v3: 441 year-like and 28 clock mentions against 747 counts in the text; 682 of 1,731 graph values), nearly perfect (year recall 0.998), so it hides where the count errors are (expansion count recall 0.964); and months and weekdays are not measured anywhere (rules 1.1 skip them). The 2.0 attempt (spaCy) was not adopted; this is a new attempt on the regex module `numbers.py`.
Definition (two groups only; TGF-C headline unchanged, see decision below):
- **TIME** = every temporal anchor: years, months (name or number), day of the month, weekday, decade and century, clock times, **durations and ages** (a number followed by a time unit: "three weeks", "6-month", "30 years old"; graph: a quantity inside a `temporal-quantity` or whose `:unit` is a time unit), numeric dates. Text side: the number mentions of `numbers.py` re-classified (year-like 4-digit tokens, clock, decade, a number next to a month name or in front of a time unit) plus NEW mentions for month names and weekday names (`M:3`, `W:monday`; "May" and "March" only next to a number or after in/of/since/until/during/from/by/early/late, because they are also verbs). Graph side: `:year :year2 :month :weekday :day :time :decade :century`, weekday/month concepts under date-entity, and quantities of temporal-quantity nodes.
- **QUANT** = everything else numeric (counts, measures, money, percentages, scores). Same required/optional logic and the same named exclusions as 3.0.
- `set_rules("3.1")` gives categories NUM (= QUANT) and TIME; 3.0 (all in NUM) stays as is. TIME has weight 0 in the TGF-C headline, so TGF-C under 3.1 only changes through NUM losing the temporal anchors. Whether TIME enters the headline with a weight is the user's decision after seeing it.
Pre-registered predictions (nothing run yet):
- **P1.** Precision of the mentions still reported missing, census labelled by me (one reader): TIME >= 0.80 and QUANT >= 0.80. If not, say so; I expect TIME to have few misses (tens) and QUANT to stay near the 0.75 of 01n.
- **P2.** TIME F >= 0.97 on v3 and the expansion; QUANT F lower than the combined NUM F of 3.0 (0.976 v3, 0.955 expansion) because the easy years leave it.
- **P3.** Months and weekdays add anchors that were not measured before (report their number and their recall); I make no prediction on their recall beyond "not below the year recall".
- **P4.** On the release gold the direction of TIME v3-vs-release is not decided before running; the release is labelled too (it is small) and the tokenised-text fix is already in.
- Forking path: the definition was set after seeing that dates are almost perfect, so TIME is a control and a coverage gain (months, weekdays, durations), not a hypothesis test; the labelled census is the only fair test.

### 01o first result (2026-12-13): the split works mechanically, but P1 is NOT tested and P2 is not met; exploratory, not adopted
Code: `numbers.py` (`extract_all`, `month_mentions`, `categorise`, `graph_values(temporal=True)`, `anchors_*(cat)`), `set_rules("3.1")` (categories NUM = quantities, TIME = everything temporal; TIME weight 0 in the headline), 18 tests, run `02_tgf_on_data/time31_compare.py` (frozen snapshot, no spaCy), results `time31_compare.json` and `time31_missing_*`.
| set | NUM (quantities) F [95%] | TIME F [95%] | TIME recall by kind |
|---|---|---|---|
| v3 | 0.956 [0.942, 0.968] (t 522) | 0.966 [0.952, 0.977] (t 981, g 1,195) | month 0.996 (231), weekday 1.0 (56), year 0.984 (437), duration/day/other 0.991 (228), clock 0.793 (29) |
| expansion | 0.900 [0.872, 0.925] | 0.922 [0.899, 0.941] | month 0.985 (461), weekday 0.967 (61), year 0.982 (848), other 0.941 (488), clock 0.904 (83) |
| release gold (414) | 0.926 [0.829, 0.971] (t 74) | 0.901 [0.774, 0.966] (t 35, g 50) | only 35 anchors: not enough to say anything |
- **P2 not met:** TIME F is 0.966 (v3) and 0.922 (expansion), below the predicted 0.97. The prediction that quantities alone score lower than the combined NUM of 3.0 (0.976 / 0.955) holds (0.956 / 0.900).
- **P3:** months and weekdays are new anchors: 231 + 56 in v3 and 461 + 61 in the expansion (about 29% of the temporal mentions of v3), with recall 0.996-1.0 (v3) and 0.97-0.99 (expansion), not below the year recall.
- **Cost of splitting:** the split adds misclassification noise. Before the age fix 24 of the 35 v3 quantity misses were values that sit unmatched in the TIME graph bag (ages "aged 16 to 24", "at the age of 79"; "about six months" with an approximator node; "17th century" with an ordinal under a century node; "three times a year"; clocks written "04.00 UTC"). Those I fixed (rules in `categorise` and in the graph-side closure); some remain, so part of the NUM and TIME misses are cross-category and not real misses. Combined (3.0) F stays the more robust single number; the split is useful to look at dates apart.
- **TIME support is the weak side in the expansion (S 0.88):** the graph states dates repeatedly (a `:year` twice for one mention, `:op1` of ranges "6-12 months") or from context; not a detector problem.
- **NOT done:** P1 (hand-labelled precision of the misses for TIME and QUANT): not run, so nothing here is validated against a human reading; the census would be about 160 items (v3 all, expansion TIME all, expansion NUM sample). Until it is run, 3.1 is exploratory and 3.0 stays the one with measured precision (0.75).

## 01p Damage by a fixed number of edits per sentence (1, 3, 5), for TGF-C and TGF-R, written 2026-12-14 BEFORE the code (request of the user: "damage the graph, see how the metric reacts and compute the drop... a fixed number of changes, 1, 3, 5 per sentence... we do not need all the sentences")
Why: 01a damages a share of the eligible sentences, so the rows are not comparable as amounts of damage (24 sentences can lose a negation, 306 can receive one). Here every row has the same unit: the same number of damaged sentences and a fixed number of edits in each.
Design: T-ours (311 sentences, 18 documents), rules 1.1, the 01a operators (11 TGF-C-visible, 4 TGF-C-blind) plus one new operator written for this test, `CUE-relabel` (the label of one cause/condition/concession/purpose/temporal edge becomes `:mod`; the two nodes stay joined). For each operator, 24 sentences are drawn at random among the eligible ones (seed 0; 24 = the smallest eligible set, `NEG-drop`) and receive k = 1, 3, 5 edits each (the operator is applied k times in a row to the output of the previous one, with different random draws; if no target is left, fewer; the number of edits actually applied is reported). The score is always computed on all 311 sentences, so every row starts from the same undamaged value. TGF-C: the TGF-core of the 311 sentences. TGF-R: LINK F (`F_link`), role plausibility (`rho`) and the pooled recall of relation cues, all three with the rule-based aligner and the spaCy parser, as in 01g.
Pre-registered predictions (nothing run yet):
- **P1.** For the 11 visible operators the TGF-C score falls at each step (k = 1 > 3 > 5 in damage); the 4 blind operators leave it exactly unchanged.
- **P2.** `NEG-add` is the largest fall at every k, and `INS-EVT` and `EVT-del` are among the smallest (equal weights: few negation anchors, many event anchors).
- **P3.** TGF-R: `ROLE-swap` lowers `rho` clearly and leaves `F_link` within 0.005; `REWIRE` lowers `F_link`; `CUE-relabel` lowers the cue recall and leaves `F_link` and `rho` unchanged; `ASPECT-chg` and `MODAL-chg` change nothing in TGF-R. `EVT-del` (the node stays) leaves `F_link` unchanged.
- **P4.** The content operators (`NAME-del`, `NUM-del`, ...) move TGF-R by less than 0.01 at k = 5, because the nodes stay in place.
- Limits fixed in advance: one random draw of 24 sentences per operator (seed 0): the draw itself is a source of variation that the document bootstrap does not cover; repeated edits of a `chg` operator may fall on the same target, so the real number of changed items can be below k (the applied edits are counted, the distinct changed items are not).

### 01p result (2026-12-14): `inject_k.py`, T-ours 311 sentences, 24 damaged sentences per operator, k = 1, 3, 5 edits; results in `results/2026-12-10/01_perturbation/inject_k.json`
Start: TGF-core 0.888, `F_link` 0.672, `rho` 0.987, cue recall 0.926.
| operator | TGF k=1/3/5 | applied edits (k=1/3/5) |
|---|---|---|
| NEG-drop | 0.671 / 0.466 / 0.029 | 1.0 / 1.21 / 1.25 |
| NEG-add | 0.813 / 0.752 / 0.731 | 1.0 / 2.25 / 2.79 |
| INS-NUM | 0.867 / 0.831 / 0.802 | 1 / 3 / 5 |
| NUM-chg | 0.847 / 0.829 / 0.821 | 1 / 3 / 5 |
| NUM-del | 0.868 / 0.850 / 0.843 | 1.0 / 1.79 / 2.04 |
| INS-NAME | 0.881 / 0.869 / 0.857 | 1 / 3 / 5 |
| NAME-chg | 0.873 / 0.865 / 0.865 | 1.0 / 1.54 / 1.54 |
| NAME-del | 0.877 / 0.872 / 0.871 | 1.0 / 1.71 / 1.83 |
| EVT-rep | 0.883 / 0.877 / 0.874 | 1 / 3 / 5 |
| INS-EVT | 0.885 / 0.880 / 0.875 | 1 / 3 / 5 |
| EVT-del | 0.885 / 0.881 / 0.878 | 1.0 / 2.5 / 3.25 |
| ROLE-swap, ASPECT-chg, MODAL-chg, REWIRE, CUE-relabel | 0.888 at all k | |
TGF-R: `ROLE-swap` rho 0.941 / 0.941 / 0.933; `CUE-relabel` cue recall 0.821 / 0.810 / 0.810; `EVT-del` F_link 0.662 / 0.651 / 0.645; `EVT-rep` 0.665 / 0.660 / 0.656; `REWIRE` 0.669 / 0.667 / 0.664; every other operator moves each of the three by at most 0.004.
- **P1 mostly holds:** the 11 visible operators fall with k, except that `NAME-chg` is flat between k = 3 and 5 (repeated edits fall on the same targets; 1.54 applied). The 4 blind operators leave TGF exactly unchanged.
- **P2 does NOT hold:** `NEG-add` is not the largest fall; `NEG-drop` is, and it collapses (0.029 at k = 5) because the 24 sentences are all the ones with a negation and removing them leaves the negation F near 0, so the geometric mean falls to its floor. `INS-EVT` and `EVT-del` are among the smallest, as predicted.
- **P3 holds for ROLE-swap (rho 0.987 to 0.941, F_link unchanged), CUE-relabel (cue recall 0.926 to 0.821, F_link and rho unchanged) and for ASPECT/MODAL (no change); REWIRE lowers F_link, but only by 0.003-0.008. It does NOT hold for `EVT-del`: F_link falls 0.672 to 0.645, probably because the rule-based aligner cannot align the changed concept (not checked).**
- **P4 mostly holds:** names, numbers, negations and insertions move TGF-R by at most 0.004; `EVT-rep` (0.016) and `EVT-del` (0.027) exceed 0.01, for the same aligner reason.
- Not done: more than one random draw of the 24 sentences; the distinct changed items per sentence (only applied edits are counted); Smatch on the same damaged graphs.

## 01q More damages, and Smatch next to TGF, in the 01p design (request of the user: "include smatch there and maybe more perturbations, and if some seem not to change maybe we should improve the metric"), written 2026-12-14 BEFORE running
Same design as 01p (T-ours, 24 damaged sentences per operator, k = 1, 3, 5, rules 1.1, seed 0). Added: (a) Smatch of the damaged graphs against the undamaged ones, over the 311 sentences (starts at 1.000; a reference-based number, not comparable in scale with TGF, which starts at 0.888); (b) six new operators in `operators.py::EXTRA_OPERATORS` (kept out of `OPERATORS` so the older scripts are unchanged): `SENSE-chg` (sense number of an event, buy-01 to buy-02), `NAME-swap` (two names exchange their strings), `NEG-move` (the negation moves to another event), `ARG-del` (an argument and what hangs only from it disappears), `COREF-break` (a shared node is split in two), `ARG-chg` (one argument label changes, not a swap). Eligible sentences on T-ours: SENSE-chg 307, NAME-swap 94, NEG-move 20 (fewer than 24: all 20 are damaged), ARG-del 311, COREF-break 203, ARG-chg 311.
Pre-registered predictions:
- **P1.** TGF-core does not move for `SENSE-chg`, `NAME-swap`, `NEG-move` and `ARG-chg` (names, numbers, negations and events keep their counts and words: attachment and sense are not read). It falls for `ARG-del` (content disappears with the argument).
- **P2.** `COREF-break` moves TGF-core by less than 0.01 at k = 5 (it only adds a copy of a non-name concept; it moves the event precision if the copy is an event).
- **P3.** Smatch falls for every operator that changes the graph (all of the above, including the structural ones), by small amounts for the ones that touch one triple (`NEG-drop`, `NEG-add`, `NUM-del`) and more for `ARG-del`; it stays 1.000 for none of the damages (RENAME/REORDER are not in this design).
- **P4 (what would make me change the metric).** Any damage that a reader would call a meaning error (wrong sense, name swapped, negation on the wrong event, wrong role) and that leaves TGF at exactly 0.888 is a candidate for improvement; which fix, and whether it is worth its cost, is decided after seeing the numbers, one change at a time, with its own pre-registration. TGF-core is content by definition: roles, aspect and modal strength are the job of the relation component and of the completeness numbers, not a defect of the content score.

### 01q result (2026-12-14): `inject_k.py` (22 operators, Smatch added); `results/2026-12-10/01_perturbation/inject_k.json`
Start: TGF-core 0.888, Smatch 1.000 (against the undamaged graph), `F_link` 0.672, `rho` 0.987, cue recall 0.926. Eligible (T-ours): SENSE-chg 307, NAME-swap 72 (after the fix below), NEG-move 20, ARG-del 311, COREF-break 203, ARG-chg 311.
| operator | TGF k=1/3/5 | Smatch k=1/3/5 |
|---|---|---|
| ARG-del | 0.886 / 0.881 / 0.878 | 0.992 / 0.984 / 0.979 |
| SENSE-chg, NAME-swap, NEG-move, COREF-break, ARG-chg | 0.888 at all k | 0.996-0.998 / 0.995-0.999 / 0.994-0.999 |
Smatch after 5 edits ranges 0.976 (INS-NAME) to 0.999 (NEG-drop, NEG-move); at k = 5 NEG-drop: TGF 0.029, Smatch 0.999.
TGF-R: `ARG-chg` rho 0.985 / 0.985 / 0.979; `ARG-del` F_link 0.669 / 0.663 / 0.657; `NAME-swap` F_link 0.666 (all k; start 0.672, unchanged rho 0.984 / 0.984 / 0.982); `SENSE-chg`, `NEG-move`, `COREF-break` leave the three within 0.001. The earlier 01p numbers do not change.
- **P1 holds** after a correction: the first run of `NAME-swap` exchanged only the strings that two names had in common roles, so a multiword name became a mix ("Obama Trump") and TGF fell 0.005; the operator was fixed to swap only names with the same number of words and rerun: TGF 0.888 at all k. `SENSE-chg`, `NEG-move`, `ARG-chg` leave TGF exactly unchanged; `ARG-del` lowers it (0.878 at k = 5).
- **P2 holds:** `COREF-break` leaves TGF at 0.888.
- **P3 holds in direction, with a compressed scale:** Smatch falls for every damage (0.001-0.024 at k = 5) because only 24 of 311 sentences are damaged and the score counts triples: it hardly sees the negations that TGF sees most, and falls most for inserted names and deleted arguments.
- **P4 (candidates for improving the metric):** the damages that a reader would call errors of meaning and that leave TGF-core at 0.888 are `SENSE-chg` (wrong sense), `NEG-move` (negation on the wrong event), `NAME-swap` (names on the wrong entities), `ARG-chg` and `ROLE-swap` (wrong role). Assessment, to be decided with the user: (i) **negation placement** (match each text negation to its head verb, and the graph's `:polarity -` to the event) is feasible with spaCy and the existing event matcher and is the best cost-benefit; it changes what NEG counts, so it needs its own rules version, pre-registration and a hand-labelled check; (ii) a wrong sense needs word-sense disambiguation, which is not reference-free in a cheap way: out of scope; (iii) names on the wrong entity needs alignments: out of scope for TGF-core; (iv) roles belong to the relation component, which sees them only weakly (rho 0.987 to 0.933).

## 01r Damage test on a balanced subset of "perfect" sentences (request of the user: "for those tests we have to take a balanced subset, even if it is smaller... or at sentence level"), written 2026-12-14 BEFORE running
Why: in 01p/01q the 311 sentences hold 29 negations, 119 numbers, 274 names and 798 events, so the different falls (0.0046 of TGF for one lost negation, 0.0002 for one lost event) mix two things: the metric and the frequency of the category. Here the pool is balanced on purpose.
Design: pool = the 4,362 sentences of v3 (graphs are never trained on here; the test only reads them). Selected: sentences with exactly one name, one number and one negation in the text, 2 or 3 events, and a graph that matches the text on all four categories (recall = support = 1 in each, graph anchors = text anchors), so that the undamaged TGF of the subset is exactly 1.000. 40 of them are drawn at random (seed 0). Each damage of the 22 operators gets one edit in a fraction f = 25, 50, 100% of the sentences where it can act (at most 40), so that each row damages the same number of anchors of its category. Reported: TGF-core, Smatch against the undamaged graph, and the three relation measures (their start values are computed on the same subset). No intervals (a built test, not a sample); the 40 sentences are one random draw.
Pre-registered predictions:
- **P1.** The undamaged TGF of the subset is 1.000 (by construction); if not, the selection is wrong.
- **P2.** With balance, the gap between categories shrinks: at f = 25% and 50%, `NAME-del`, `NUM-del` and `NEG-drop` (each removes one anchor and its graph twin) fall by the same amount within 0.02 of TGF, `NAME-chg`, `NUM-chg` and the spurious insertions within 0.03 of each other; events fall less (2-3 anchors per sentence). If `NEG` still stands out, the difference is in the formula and not in the frequency.
- **P3.** At f = 100% every category-wide loss (`NAME-del`, `NUM-del`, `NEG-drop`) reaches the floor (TGF about 0.03), because one F1 goes to zero.
- **P4.** The damages unseen by TGF-core (roles, aspect, modal, rewire, relabel, sense, negation moved, split node) stay at 1.000; Smatch falls a little for each.
- `NAME-swap` needs two names in a sentence: not applicable here (exactly one name), reported as such.

### 01r revision (2026-12-14, still before any result): only 14 sentences qualify, and the unit of damage becomes a share of the anchors
The selection step found that in the 4,362 sentences of v3 only 14 sentences contain a name, a number, a negation and an event with every anchor recalled and supported (1 with exactly one anchor of each kind), so the "40 sentences with exactly one of each" plan cannot be run. The user's remark that the metric is used per document and a small test is enough fits this: the test uses those 14 sentences (names 31, numbers 23, negations 14, events 46 in the text, TGF = 1.000 undamaged). They are still not balanced in count, so the damage is defined as **the same share of the anchors of the category** (25, 50, 100% of its anchors; edits are spread over the sentences, one or several per sentence), not the same number of sentences. Damages that are not tied to a category (roles, aspect, modal strength, rewire, relabel, sense, negation moved, split node, argument deleted) damage the same share of the sentences, one edit each. Insertions add the same number of spurious anchors as the share of the category's real anchors. With equal weights and every F starting at 1, the same share of lost anchors gives the same R and S in each category; P2 becomes: at each share, `NAME-del`, `NUM-del`, `NEG-drop` and `EVT-del`... (the deleting damages) fall by the same TGF within 0.03 of each other, and the earlier larger fall of the negation is explained by its frequency. If not, the difference is in the formula. P1, P3 and P4 are unchanged (P3: at 100% a category-wide loss reaches the floor, about 0.03).

### 01r result (2026-12-14): `inject_balanced.py`, 14 perfect sentences of v3, damage as a share of the anchors; `results/2026-12-10/01_perturbation/inject_balanced.json`
Start: TGF-core 1.000 (anchors in the text: names 31, numbers 23, negations 14, events 46), Smatch 1.000, F_link 0.663, rho 0.897, cue recall 0.900.
| damage (share of anchors) | TGF 25 / 50 / 100% | Smatch 25 / 50 / 100% |
|---|---|---|
| NAME-del | 0.961 / 0.917 / 0.691 | 0.984 / 0.964 / 0.929 |
| NUM-del | 0.968 / 0.922 / 0.632 | 0.996 / 0.993 / 0.986 |
| NEG-drop | 0.955 / 0.904 / 0.032 | 0.998 / 0.996 / 0.992 |
| EVT-del | 0.964 / 0.927 / 0.693 | 0.986 / 0.972 / 0.945 |
| INS-NAME / INS-NUM / INS-EVT / NEG-add at 100% | 0.918 / 0.904 / 0.921 / 0.904 | 0.915 / 0.986 / 0.948 / 0.992 |
| ROLE-swap, ARG-chg, ASPECT, MODAL, REWIRE, CUE-relabel, NEG-move, NAME-swap, COREF-break | 1.000 | 0.969-0.998 (100%: 0.969-0.987) |
| SENSE-chg | 1.000 / 1.000 / 0.998 | 0.995 / 0.992 / 0.983 |
| ARG-del | 0.996 / 0.986 / 0.958 | 0.995 / 0.980 / 0.910 |
TGF-R at 100%: ROLE-swap rho 0.517, ARG-chg rho 0.828, CUE-relabel cue recall 0.700, EVT-del F_link 0.297, EVT-rep 0.449, NAME-del 0.576, ARG-del 0.592, NAME-swap 0.612, REWIRE 0.641; the rest within 0.023 of the start.
- **P1 holds** (TGF 1.000 undamaged). **P2 holds**: at 25% the four deleting damages fall within 0.013 of each other (0.955-0.968), at 50% within 0.023 (0.904-0.927): the extra fall of the negation in 01p/01q was its frequency (14 against 46 events here; 29 against 798 in T-ours), not the formula; the weights are equal by design, so one negation weighs more than one event.
- **P3 holds only for the negation**: `NEG-drop` at 100% reaches the floor (0.032); names, numbers and events stay at 0.691, 0.632 and 0.693 because some of their anchors are not reached by the operators (not checked which); the prediction that every category-wide loss would reach the floor was wrong.
- **P4 holds**: the unseen damages leave TGF at 1.000 (0.998 for `SENSE-chg` at 100%). Smatch falls for all of them, 0.910-0.992 at 100%.
- Observed, not predicted: inventing costs less than losing at the same share (0.904-0.921 against 0.032-0.693 at 100%); Smatch hardly sees the negations (0.992 when all are removed).
- Limits: 14 sentences, one random order, no intervals; the sentences are those where everything matches, which are probably easier than average.

### 01r addition (2026-12-14, before the rerun): do invented things that are not names, numbers, negations or events get penalised?
Two operators added to `EXTRA_OPERATORS`: `INS-CONCEPT` (a spurious common-noun concept without sense number hangs from the top node) and `INS-EDGE` (a spurious `:mod` relation between two nodes that are not linked). Prediction: TGF-core stays at 1.000 for both (its graph anchors are names, numbers, negations and sense-numbered events; a plain concept and an edge are not anchors), Smatch falls for both (it counts every triple), and TGF-R `F_link` falls for `INS-EDGE` only (its precision counts edges with aligned nodes). Same 14 sentences, same shares, rerun of the whole script.
- **Result of the addition (rerun of 01r):** `INS-CONCEPT` and `INS-EDGE` leave TGF-core at 1.000 at 25 / 50 / 100% (as predicted); Smatch falls for both (INS-CONCEPT 0.995 / 0.992 / 0.984; INS-EDGE 0.998 / 0.996 / 0.992); `F_link` for `INS-EDGE` 0.663 / 0.658 / 0.662, that is, at most 0.005 and not monotone: the prediction that the link measure would see the invented edge holds only as noise-level movement, so it is not seen. All other rows of the first run are unchanged.

## 01s Placed negation (rules 3.2 = rules 3.0 + NEG placed), written 2026-12-14 BEFORE the code (request of the user: "then we should improve the metric a little so that it is better")
Why: in 01q/01r a negation moved to another event (`NEG-move`) leaves TGF-core at 1.000, because NEG matches by count (`r = s = min(t, g)`). It is the cheapest meaning error to catch with what we already have (spaCy and the event matcher). The invention of content that is not a name, number, negation or event (a spurious concept, a spurious relation) is the other gap; it is NOT touched here (one change at a time; a possible later step: a fifth category).
Definition (rules 3.2; `set_rules("3.2")`; default 1.1 unchanged): text side, every cue of dependency `neg` (not, n't, never) is linked to the lemma it negates (the head verb; if the head is a copula, its adjective or noun complement); the other cues (no, nobody, nothing, without, nor) are not placed. Graph side, every `:polarity -` is linked to the concept it sits on (its lemma and PropBank aliases). Recall: a placed cue is **recalled** if the graph has an event with that lemma and some such event is negated; **not recalled** if the graph has an event with that lemma and none of them is negated (misplaced or lost); if the graph has no event with that lemma, the cue cannot be checked and is counted as before (by count). Support: a negated graph node is **supported** if it is matched by a placed cue, or if some cue (unplaced or unverifiable) is left to pair with it; it is **not supported** if the text has a verb with that lemma that is not negated while no cue is left. Counts t and g are unchanged (cues, `:polarity -`), so a sentence with no misplacement scores exactly as in 3.0.
Calibration (as for NUM, single reader): a sample of the negations that 3.2 calls misplaced on v3 and on the release gold, labelled "really misplaced / lost" or "metric error", target precision at least 0.80 like the NUM target; if it is below, say so and do not adopt.
Pre-registered predictions (nothing run yet):
- **P1.** On the damage test of 01r (14 sentences) `NEG-move` falls under 3.2 (TGF at 100% below 0.95), `NEG-drop`, `NEG-add` and every other row are unchanged to three decimals, and the undamaged start stays 1.000.
- **P2.** On v3 and on the release gold the TGF-C changes by at most 0.01 (placement affects few sentences); the number of negations called misplaced is below 10% of the negations.
- **P3.** The precision of the flagged negations (hand-labelled sample of up to 40 per set) is at least 0.80. I expect the errors to be negation cues whose head the parser gets wrong (copula, coordination, "not only ... but").
- **P4.** The ranking and the paired differences of the three-system comparison on T-ours and of Model_Our_UMR against Model_UMR do not change in direction.

### 01s result (2026-12-14): placed negation works on the damage test but is NOT adopted: of 48 flagged negations only 4 are real (0.08)
Code: `metric.py` (`neg_heads`, `neg_placed`, `set_rules("3.2")` = rules 3.0 + placed NEG; default unchanged), `comparison/02_tgf_on_data/neg32_compare.py`; results `neg32_compare.json`, `neg32_flagged.json`, labels in `num30_labels_neg32.json`.
Two fixes were made while building it (not after seeing results on a labelled sample): non-`neg` cues (without, nor, no) count the words around them as negated.
| set | negations | 3.0: recalled / supported | 3.2: recalled / supported | NEG F 3.0 -> 3.2 | TGF-C 3.0 -> 3.2 | sentences flagged |
|---|---|---|---|---|---|---|
| v3 (4,362) | 469 | 436 / 436 | 428 / 400 | 0.936 -> 0.888 | 0.937 -> 0.924 | 35 |
| expansion (15,916) | 1,695 | 1,520 / 1,520 | 1,499 / 1,371 | 0.923 -> 0.870 | 0.923 -> 0.910 | 148 |
| release gold (414) | 91 | 76 / 76 | 71 / 63 | 0.813 -> 0.713 | 0.867 -> 0.839 | 13 |
- **Damage test (01r, 14 sentences, rules 3.2):** start 1.000; `NEG-move` falls to 0.919 / 0.841 / 0.773 at 25 / 50 / 100% (1.1: 1.000); every NEG row (`NEG-drop`, `NEG-add`) and the rest are identical to 1.1 except `NUM-del` (0.976 / 0.946 / 0.812 against 0.968 / 0.922 / 0.632), which differs because 3.2 includes the NUM rules 3.0. **P1 holds.**
- **P3 fails clearly.** Hand labelling (single reader) of ALL negations flagged on v3 (35 sentences) and the release gold (13): **real misplacement or error: 4 of 35 on v3 (a negation on the wrong event: `appreciate` for "ways I never had before", `await` for "was not the warm welcome hug", `create` for "create one America, not two", `challenge`) and 0 of 13 on the release; pooled 4 of 48 = 0.08.** The others are metric errors: the graph is right and the parser's head is not (aux "had not announced", "no longer", determiner "no" whose predicate is the governing verb, copula and passive "was never again frightened", ellipsis "aren't", "whether or not"), or the graph uses a convention that puts the polarity on another predicate (negation raising "I don't think you see", `have-91` for "has no plans", `have-role-91` for "is not a political attack", polarity on the verb of "no stars"). I did not tune a second version on this sample.
- **P2 fails:** TGF-C falls by 0.013 on v3, 0.013 on the expansion and 0.028 on the release gold (the bound was 0.01), and 7.5%, 8.7% and 14% of the negations are flagged; almost all of them are the metric errors above.
- **Decision (for the owner):** not adopted; `set_rules("3.2")` stays as an experimental option and the headline is unchanged. The useful finding is the other side: **real misplaced negations are rare in our data (4 of 469 negations on v3, under 1%; 0 of 91 on the release)**, so the blind spot that the damage test shows (`NEG-move` 1.000) exists on synthetic damage but costs almost nothing on the real graphs. A narrower rule (verb heads only) was considered and not tried: the labelled sample shows that the verb-head cases also contain correct conventions ("needn't break" with polarity on `need`, "may not have been lost in vain" with polarity on `vain`).
- **P4 not run** (the rule is not adopted).

## 01t Hallucinations penalised as much as losses (rules 4.0 = rules 3.0 + precision per text anchor), written 2026-12-14 BEFORE the code (request of the user: "hallucinations we should punish more... so that they are not offset")
What 01r showed: inventing costs less than losing at the same share of anchors (100%: invented names, numbers, events, negations take TGF to 0.904-0.921, deleting them to 0.032-0.693). The cause is the form of precision, `S = s / g`: invented anchors also enlarge `g`, so inventing as many anchors as the text has gives `S = 0.5` and `F = 0.667` for that category, while losing all of them gives `R = 0` and `F = 0`.
Change (rules 4.0; `set_rules("4.0")`; default 1.1 unchanged): the hallucination share is counted against the text, as the loss is: `S = max(0, 1 - u / max(t, 1))`, with `u = g - s` the graph anchors that the text does not support and `t` the text anchors; recall unchanged. Inventing as many anchors as the text has now costs as much as losing them all. Everything else (anchors, matching, weights, geometric mean) is unchanged. Rules 3.0 numbers (regex) are used.
What it does NOT change: the cancellation of a lost negation and an invented one (`NEG` is matched by count: `r = s = min(t, g)`; a negation moved to another event still counts as found). Other categories match by value or lemma, so a lost name and an invented different name do not cancel. Placement of the negation was tried in 01s and not adopted.
Pre-registered predictions (nothing run yet):
- **P1.** Damage test of 01r (14 sentences): at 100% inserting spurious names, numbers or events and adding negations takes TGF to 0.05 or below (the same collapse as deleting a whole category); at 25% and 50% inserting and deleting are within 0.02 of each other for each kind. The seen deleting damages and the unseen damages (roles, aspect, ...) are unchanged.
- **P2.** On the gold sets (v3, the expansion, release gold) TGF-C changes by at most 0.02 (their graphs have few unsupported anchors) and their order does not change.
- **P3.** On the model outputs on T-ours TGF-C falls more than on the gold (the models invent more); the sign of the paired difference between Model_Our_UMR and Model_UMR does not change.
- **P4.** TGF-C of every system falls on T-release by more than on T-ours? No prediction.

### 01t result (2026-12-14): rules 4.0 punishes inventions as much as losses and separates the models more, but it is brittle on small sets; exploratory, not adopted
Code: `metric.py` (`PREC_RULES`, `set_rules("4.0")`), `comparison/02_tgf_on_data/halluc40_compare.py`, `inject_balanced.py` with `TGF_RULES=4.0`; results `halluc40_compare.json`, `inject_balanced_r40.json`.
- **P1 holds mostly (damage test, 14 sentences):** at 100% inserting spurious names, numbers, events and adding negations gives 0.032 in all four (the same collapse as `NEG-drop`; under 3.2 they were 0.904-0.923); at 25% inserting and deleting are within 0.02 of each other (INS-NAME 0.961 / NAME-del 0.961; NEG-add 0.955 / NEG-drop 0.955); at 50% within 0.02 for names and negations (0.899 / 0.917; 0.904 / 0.904) but 0.042 for numbers (0.904 / 0.946) and 0.023 for events (0.904 / 0.927). The spurious concept and relation (`INS-CONCEPT`, `INS-EDGE`) are still 1.000: this rule does not touch non-anchor content. Seen deleting damages and unseen damages unchanged.
- **P2 holds for the sets that matter and fails marginally for one:** TGF-C (rules 3.0 -> 4.0): v3 0.937 -> 0.933, expansion 0.923 -> 0.918, T-ours gold 0.916 -> 0.912, release gold 0.867 -> 0.843 (0.024, just above the 0.02 bound); order of the sets unchanged.
- **P3 holds, with a warning.** On T-ours (rules 3.0 -> 4.0): v2 adapter 0.868 -> 0.858, Model_Our_UMR 0.882 -> 0.875, Model_UMR 0.809 -> **0.740** (names .763 -> .744, negations .704 -> .559, events .865 -> .792). The gap Model_Our_UMR minus Model_UMR goes from 0.073 to 0.135 (point estimates; the paired document-bootstrap interval is [0.030, 0.109] under 3.0 and [0.059, 0.836] under 4.0: the upper end is an artefact of resamples where a category reaches 0). The sign does not change. The models that invent more are punished more.
- **The brittleness (the main finding):** on T-release (61 sentences) Model_UMR goes 0.696 -> **0.023** because its numbers F1 goes to exactly 0 (it invents at least as many numbers as the text has, S = 0), and one category at zero collapses the geometric mean to its floor; Model_Our_UMR 0.805 -> 0.748 (numbers .875 -> .667). With few anchors of a kind (per document, per few sentences) a single burst of invented anchors does this; the bootstrap intervals under 4.0 on small sets have lower ends near 0.02 for the same reason. Rules 3.0 is stable because S never reaches 0 by invention alone.
- **Cancellation not addressed:** a lost negation plus an invented one still counts as found (count matching); 01s showed that placing them by lemma is not reliable.
- **Decision (for the owner), options:** (a) keep 3.0 as it is; (b) adopt 4.0 only for corpus-level reports (hundreds of sentences: the gold sets move by 0.004-0.005) and not for single documents or small tests; (c) adopt 4.0 and soften the floor of the geometric mean (now `max(F, 1e-6)`; a floor of 0.01 would turn a collapse to about 0.27 instead of 0.03), which changes the 01a/01r numbers too and needs its own pre-registration. Single run, one seed; the floor choice is not validated.

## 01u Rules 4.1 (4.0 + floor 0.05), 01v data line, 01w paired differences, 2026-12-14
Written AFTER seeing 01t (the 4.0 results) and the one-document pilot below, so these are not pre-registered predictions; they document an adoption decision taken by the owner ("yes, we have to punish what is lost and the hallucinations... try it on one document, then on all of v2, v3 and UMR"). What was run and what it showed:
- **Pilot, one document (d0364: 15 sentences, 188 tokens, 6 names, 2 numbers, 4 negations, 29 events; gold TGF 0.970).** 15 kinds of damage x 1, 2, 4 edits spread over sentences; eight configurations: A current (1.1), B 4.0, C 4.0 + floor 0.05, D/E weights proportional to the anchors (t^0.5, t^1), F/G/H errors per 100 tokens `exp(-lambda E)`, lambda 0.10 / 0.25 / 0.50. Cost of one edit under A: name changed 0.043, number changed 0.154, negation removed 0.037, event deleted 0.006, event inserted 0.003 (Smatch at most 0.016 after 4 edits). Findings: F/G/H are not usable (every error costs the same whatever the category, the gold starts at 0.69/0.39/0.16 because spaCy and the gold disagree on 7 anchors, and lambda 0.5 saturates); D/E lower the sensitivity to the serious rare categories; B symmetrises inventions and losses but collapses (two inserted numbers in a document with two: fall 0.937); C is B with a bounded collapse (0.510). Damages blind to every configuration (roles, senses, invented concept, argument deleted without anchors): 0.000. Script `pilot_one_document.py`, result `pilot_one_document_d0364.json` (rerun after saving it: identical numbers).
- **Rules 4.1** (`metric.py`: `set_rules("4.1")`, `FLOOR`): `S = max(0, 1 - (g - s)/max(t, 1))` and `max(F, 0.05)`. Default of the library unchanged (1.1).
- **01u gold and models** (`02_tgf_on_data/rules41_compare.py`, `rules41_compare.json`; v3 read before `v3/reviewed` existed, same content): 1.1 / 3.0 / 4.0 / 4.1 on v3, release gold, T-ours and T-release gold, and the three systems. 4.0 = 4.1 on every set of 300 sentences or more; they differ only where a category collapses (T-release, Model_UMR: 0.023 vs 0.349). Numbers in `evaluation/tgf/README.md` 3.10.
- **01v data line** (`analysis_data_line.py`, `analysis_data_line.json`): AMR-converted 0.824, release gold 0.843, v1 0.864, v2 0.931, v3 0.932, expansion (unrevised parser output) 0.923, v3 + expansion 0.926 (4.1); the 1.1 values reproduce the published ones (0.746, 0.844, 0.828, 0.898, 0.898).
- **01w differences** (`paired_data_line.py`, `paired_data_line.json`): v2 - v1 (98 shared documents) [0.054, 0.087]; v3 - v2 [0.000, 0.003]; v2 - release gold [0.063, 0.153]; v1 - release gold [-0.009, 0.087]; release gold - AMR-converted [-0.039, 0.051]; v1 - AMR-converted [0.019, 0.073].
- **Damage test again under 4.1** (`inject_balanced.py`, `TGF_RULES=4.1`, `inject_balanced_r41.json`; same 14 sentences as 01r): inventing costs as much as losing at 25/50%, the floor is 0.473 at 100%; the 12 unseen damages remain at 1.000 (negation moved, spurious concept/edge included).
- **Limits (stated, not fixed):** floor 0.05 not calibrated; the NUM module's precision (0.75) is below its own target (0.80); NEG still cancels by count; one seed; the pilot is a single document; the expansion is parser output, not gold. The first reading of `v3` for the damage test came from before `v3/reviewed` was revised again (EVT graph anchors 58 instead of 59 in these 14 sentences).
