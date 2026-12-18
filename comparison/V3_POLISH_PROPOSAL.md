# v3: what is still weak and how to polish all 200 documents (evaluation session, 2026-12-13)

For the session that builds `dataset/data/v3`. I did not edit any dataset file. Numbers: official UFAL validator on v3; TGF-core on v2.

## State of v3
230 of 4,362 sentences carry at least one sentence-level validator message; 105 of those are only the relative-clause artefact (the validator follows an inverted `-of` as an arrow; no real defect). About 125 sentences (2.9%) have a real open item:
- **61 real loops** (the 242 cycle messages are all still there). Patterns: `:ARG0 + :purpose` 13, `:ARG1 + :condition` 9, `:ARG1 + :manner` 7, `:ARG1 + :temporal` 7, `:ARG0 + :cause` 3, `:ARG0 + :condition` 3, `:ARG0 + :topic` 2, other 1. Per-sentence path: `results/2026-12-10/03_validator/findings_v2.json` (type `cycle-real`).
- **33 events without `:aspect`** (none is an abstract predicate, so each needs a value by A5).
- **28 repeated relations** on one node. **15 numbered roles with a bare value.** **4 `:li` with an unquoted number.**
- About 6 possible missing dates or numbers (`d0455-s089` "In 2007" is clearly absent).

## Proposal to polish, in order of value
1. **Loop rule** (one guideline line, then 61 edits). Proposed wording: "A clause that modifies a coordination AND takes it as an argument is attached to the single event it modifies (the head event or the nearest conjunct), never to the coordination node; the coordination stays only as the argument." Example `d0039-s036`: `or :condition allow-01`, whose `:ARG1` is that same `or`. A person confirms the attachment point.
2. `:aspect` on the 33 events (A5 procedure; the calibrated fixer may do it) and the 28 repeated relations (usually two children that belong under a coordination, R9).
3. Decide once: `:li` (our guideline says a quoted string, the validator wants a node) and numbered roles with a bare value (should be a node, e.g. a quantity).
4. After the fixes, re-run the validator and report which messages are gone and whether any was added (same check as v3: 381 to 322 messages, 0 added).

## Lowest TGF-core categories (on v2, per-category F)
Quantities alone 0.778 (UMR release gold 0.830), events 0.908, names 0.929, negations 0.934, dates 0.942. Quantities are the lowest. Most apparent number misses I read were extractor limits ("one" in "no one", numbers inside names, bracketed conversions), but I have NOT read the quantity-only misses, so I cannot say how many are real. Events have not been diagnosed. I can produce per sentence (a) text quantities missing in the graph and (b) text verbs with no event concept in the graph.

## Not measured by any of my checks
Whether each relation is the right one (R2 and similar judgement rules). Only a sample read by two people shows that; a blind sheet of about 100 sentences (50 ours, 50 release) can be built.
