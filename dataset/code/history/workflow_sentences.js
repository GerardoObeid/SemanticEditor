export const meta = {
  name: 'v2-sentence-revision',
  description: 'v2 sentence-level revision in batches: Haiku full + focused review, Sonnet repair, Haiku verify',
  phases: [
    { title: 'Review', detail: 'Haiku: one full review and one focused review per batch', model: 'haiku' },
    { title: 'Repair', detail: 'Sonnet decides, reads every sentence, writes graphs', model: 'sonnet' },
    { title: 'Verify', detail: 'Haiku checks each repair against the text', model: 'haiku' },
    { title: 'Judge', detail: 'Sonnet, small context: accept, fix or reject each held change', model: 'sonnet' },
  ],
}

// args: { work: "<absolute path of the work folder with packets/>", docs: ["d0011", ...], batch: 3 }
const ROOT = '/Users/gerardo_obeid/Desktop/SEMPROJ'
const W = args.work
const SHEET = ROOT + '/dataset/guidelines/REVIEW_SHEET.md'
const FULL = ROOT + '/dataset/guidelines/OUR_GUIDELINES.md'
const CHECK = `cd ${ROOT} && venv/bin/python dataset/code/v2/tools.py checkfile`
const BATCH = args.batch || 3

const CODES = `Finding codes (closed list): SENSE (wrong roleset, or lemma-00 although the lemma has rolesets), EVENT_NOUN (event nominal as bare noun or vice versa), ROLE (wrong numbered role or wrong non-core relation), ABSTRACT (wrong abstract predicate or slot; copula choice), MODAL (wrong :modal-strength), ASPECT (wrong :aspect), NAME (name strings: accents, articles, non-names, missing name), ENTITY_TYPE (wrong entity type), SPEECH (speech cue without speech event, or the reverse), MISSING (meaning in the text missing from the graph), EXTRA (graph says something the text does not, e.g. a removed heading), NUMBER (:refer-number / :refer-person), OTHER (a real defect not covered; name the rule).`

const SOURCES = `Everything you need is in the files named here: the rules in ${SHEET} (the full text ${FULL} only if a rule there is unclear), and in each packet the rolesets of every lemma used ("frames"). Do not look up anything else.`

function files(docs, dir) { return docs.map(d => `${W}/${dir}/${d}.json`).join(', ') }

function reviewPrompt(docs, run) {
  const focus = run === 'b'
    ? `Review ONLY the sentences that have something in "gate_v11", "flags" or "cues", "possible_source_hole": true, or a non-empty "text_changes". Skip the others.`
    : `Review EVERY sentence.`
  return `You are reviewer ${run} of English UMR sentence graphs. Work alone; another reviewer works independently.
${SOURCES}
Packets: ${files(docs, 'packets')}. Each sentence has its text (the reference), its graph, "gate_v11" (program-found hard issues: each MUST get a finding), "flags", "cues" (hedge -> check :modal-strength; habitual -> :aspect; speech -> speech event; copula -> abstract predicate choice), "text_changes" (a heading removed from the text may still be in the graph: EXTRA).
${focus}
Report real defects only. ${CODES} Never report conventions listed under "Not defects" in the sheet.
Also, per packet: label each "restore_candidates" item (by index) as sentence | heading | title | list_item | fragment ("sentence" = real running text that belongs in the document); for sentences with "possible_source_hole": true say whether words are really missing from the text.
For EACH document write one file with the Write tool, ${W}/review_${run}/<doc_id>.json:
{"doc_id": "...", "findings": [{"sent_id": "...", "node": "variable or 'new'", "code": "...", "current": "snippet or ''", "proposed": "exact concept/role/value or small PENMAN fragment", "rule": "rule id", "confidence": "high|medium|low", "why": "<= 12 words"}], "restore": [{"index": 0, "label": "...", "why": "<= 8 words"}], "holes": [{"sent_id": "...", "missing": true, "what": "..."}]}
Write no other file. Return the number of findings.`
}

function repairPrompt(docs) {
  return `You are the adjudicator and repairer of English UMR sentence graphs. Goal: gold graphs that follow the rules exactly, changing only what is wrong.
${SOURCES}
Packets: ${files(docs, 'packets')}. Reviews (either may be missing): ${files(docs, 'review_a')} (full review) and ${files(docs, 'review_b')} (focused review of flagged sentences).
For each document:
- Accept or reject every reviewer finding (a finding both made is likely right; one made by one reviewer needs your judgement; conventions are not defects).
- Read EVERY sentence yourself against its text and add what both missed. ${CODES}
- Fix every "gate_v11" issue.
- Restore a "restore_candidates" passage only if it is a real sentence of running text; write its graph with variables r<n><first letter><n> (r1 = the first restored passage of that document).
- Drop a sentence only if words are really missing from its source text (S2a).
For each changed sentence write the COMPLETE corrected graph: keep the variables of untouched nodes, new nodes get new unique variables s<k><first letter><n>, 4-space indent, change nothing else.
Then check ALL your graphs in ONE call: write them to /tmp/v2check_<first doc_id>.jsonl (one JSON per line: {"id": sent_id, "text": ..., "graph": ...}) and run: ${CHECK} /tmp/v2check_<first doc_id>.jsonl . Fix what fails and run it again (keep the number of runs small).
Mark "unsure": true ONLY when the rules do not settle the answer or the sentence itself can be read two ways; a small doubt is not a reason (an independent judge and then a person look at every unsure item).
For EACH document write one file with the Write tool, ${W}/repair/<doc_id>.json:
{"doc_id": "...", "repairs": [{"sent_id": "...", "graph": "...", "fixes": [{"code": "...", "node": "...", "from": "...", "to": "...", "source": "both|a|b|adjudicator"}], "gate": "PASS or issues", "unsure": false, "note": "<= 20 words"}], "rejected": [{"sent_id": "...", "code": "...", "node": "...", "reviewer": "a|b|both", "reason": "<= 12 words"}], "restored": [{"after": "sent_id or null", "text": "...", "graph": "...", "gate": "PASS or issues", "unsure": false}], "dropped": [{"sent_id": "...", "reason": "..."}]}
Unchanged sentences are not listed. Write no other file except the /tmp check file. Return the number of repairs.`
}

function verifyPrompt(docs) {
  return `You check repairs of English UMR sentence graphs. Be skeptical: catch a repair that is wrong, loses meaning, or adds what the text does not say.
${SOURCES}
Originals: ${files(docs, 'packets')}. Repairs: ${files(docs, 'repair')} ("repairs": new graph for a sentence; "restored": a new sentence; "dropped": removed sentences).
For each item compare old graph, new graph and text: is every change right under the rules, and is nothing that was right lost? For a restored sentence: does the graph say what the text says? For a drop: is the text really missing words?
For EACH document write one file with the Write tool, ${W}/verify/<doc_id>.json:
{"doc_id": "...", "verdicts": [{"kind": "repair|restored|dropped", "sent_id": "sent_id, or 'after:<sent_id>' for a restored sentence", "ok": true, "problem": "'' or <= 25 words"}]}
One verdict per item. Write no other file. Return the number of verdicts.`
}

function judgePrompt(docs) {
  return `You are the independent judge of English UMR sentence graphs. You decide the changes that were held back: the annotator was unsure, a checker objected ("concern"), or the change is large.
Rules: ${SHEET} (read it). For the held items of each document run: cd ${ROOT} && venv/bin/python dataset/code/v2/judge_items.py ${W} <doc_id>
Documents: ${docs.join(', ')}. Each item gives the sentence text, the old graph, the proposed new graph (or a restored sentence, or a drop), the list of changes, why it was held, and the rolesets ("frames") of the lemmas used; look up another lemma only if you must: cd ${ROOT} && venv/bin/python dataset/code/v2/tools.py frames LEMMA
Decide each item, judging the graph against the text and the rules (not the annotator):
- "accept": the proposed graph is right and better than the old one.
- "fix": the proposal goes in the right direction but has an error; write the complete corrected graph yourself (keep untouched variables, 4-space indent).
- "reject": keep the old graph (the proposal is wrong or not better). For a drop: reject if the text is not really missing words.\n- If "old_fails_gate" lists issues, "reject" is not allowed: "accept" or "fix".\n- Items of kind "gate" have no proposal: the old graph fails the gate (the issues are listed); you MUST "fix" them.
Check ALL your "fix" graphs in ONE call: write them to /tmp/v2judge_<first doc_id>.jsonl ({"id": ..., "text": ..., "graph": ...} per line) and run: cd ${ROOT} && venv/bin/python dataset/code/v2/tools.py checkfile /tmp/v2judge_<first doc_id>.jsonl ; fix until PASS.
For EACH document with items write ${W}/judge/<doc_id>.json with the Write tool. Copy every "id" exactly as given:
{"doc_id": "...", "verdicts": [{"kind": "repair|restored|dropped|gate", "id": "...", "decision": "accept|fix|reject", "graph": "only for fix", "reason": "<= 15 words"}]}
Write no other file except the /tmp check file. Return the number of verdicts.`
}

const N = { type: 'object', properties: { n: { type: 'number' } }, required: ['n'] }
const batches = []
for (let i = 0; i < args.docs.length; i += BATCH) batches.push(args.docs.slice(i, i + BATCH))
log(`${args.docs.length} documents in ${batches.length} batches of up to ${BATCH}`)

phase('Review')
const results = await pipeline(
  batches,
  b => parallel(['a', 'b'].map(run => () =>
    agent(reviewPrompt(b, run), { label: `review ${run} ${b.join(',')}`, phase: 'Review', model: 'haiku', schema: N }))),
  (_, b) => agent(repairPrompt(b), { label: `repair ${b.join(',')}`, phase: 'Repair', model: 'sonnet', schema: N }),
  (_, b) => agent(verifyPrompt(b), { label: `verify ${b.join(',')}`, phase: 'Verify', model: 'haiku', schema: N }),
  (_, b) => agent(judgePrompt(b), { label: `judge ${b.join(',')}`, phase: 'Judge', model: 'sonnet', schema: N }),
)
return batches.map((b, i) => ({ docs: b, done: results[i] !== null }))
