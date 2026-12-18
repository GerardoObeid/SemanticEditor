export const meta = {
  name: 'v2-doclevel',
  description: 'v2 document level (guidelines v1.2): Sonnet annotates with validator loop, Haiku checks, Sonnet judges flagged documents',
  phases: [
    { title: 'Annotate', detail: 'Sonnet: timeline, conceivers, chains, cue links; validator until PASS', model: 'sonnet' },
    { title: 'Check', detail: 'Haiku flags errors against the text', model: 'haiku' },
    { title: 'Judge', detail: 'Sonnet decides each flag, writes the final file, re-validates', model: 'sonnet' },
  ],
}

// Run (pass the script inline; the repo path is not accepted as scriptPath):
//   args: { work: "<ROOT>/dataset/data/v2/work/doc_ready", groups: [["d0459"], ["d0007", "d0011"], ...] }
//   (small documents share an agent, up to 3 or about 200 events, so the rules are read once)
// Before: venv/bin/python dataset/code/v2/doc_prepare.py WORK --all   (packets of the FINAL sentences)
// After:  venv/bin/python dataset/code/v2/doc_apply.py WORK
const ROOT = '/Users/gerardo_obeid/Desktop/SEMPROJ'
const W = args.work
const SHEET = ROOT + '/dataset/guidelines/DOC_REVIEW_SHEET.md'
const GUIDE = ROOT + '/dataset/guidelines/OUR_GUIDELINES.md'
const ASSEMBLE = (doc) => `cd ${ROOT} && venv/bin/python dataset/code/v2/doc_prepare.py --assemble ${W} ${doc}`

const FORMAT = `{"doc_id": "...", "temporal": [{"event", "rel", "other"}], "conceivers": [{"event", "conceiver"}], "conceiver_parents": {"<conceiver>": "<parent>"}, "missing_strength": [{"event", "strength"}], "coref": [[...]], "same_event": [[...]], "relations": [{"rel", "from", "to", "cue"}], "sentence_flags": [{"node", "field", "current", "proposed", "why"}], "notes": ["<= 20 words each"]}`

function annotatePrompt(docs) {
  const doc = '<doc>'
  return `You annotate the DOCUMENT LEVEL of the English documents ${docs.join(', ')}, one after the other (each is independent). Their UMR sentence graphs are final: you link their nodes and never change them.
Rules: ${SHEET} (read it all; section 7 of ${GUIDE} only if a rule there is unclear).
Packet of each document: ${W}/packets/<doc>.json. "view": every sentence with its nodes (variable, concept, EVENT or ENTITY, arguments, aspect, modal-strength). "events" with their graph strength; "events_without_strength" (you MUST give each one in missing_strength); "conceiver_candidates" (the program's modal sources: correct them only where wrong or missed); "same_name_groups" (check each); "cue_sentences".
For each document write the annotation to ${W}/annotate/<doc>.json with the Write tool, as ${FORMAT}. Use only variables from the view. For a long document work through it about 15 sentences at a time, keeping the earlier links, but write one file.
Then run: ${ASSEMBLE}  (with the document id in place of <doc>)
It builds the modal tree and validates. Fix the file until it prints PASS (few runs). Write no other file. Return the total number of temporal links.`
}

function checkPrompt(docs) {
  const doc = '<doc>'
  return `You check the document-level annotations of the English documents ${docs.join(', ')}, each against its text. Be skeptical; flag only real errors under ${SHEET} (read it; section 5 lists what is never a defect).
Text and nodes: "view" in ${W}/packets/${doc}.json. Annotation: ${W}/assembled/${doc}.json ("annotation": temporal, modal, coref, same_event, relations, missing_strength, sentence_flags).
Flag: a temporal relation that contradicts an order word, a date, the tense or the story (also "overlap" where the events do not share time); a modal source that is not the one who says or believes the event, or a missed source ("according to"); a missing_strength value that contradicts the text; a coref chain joining different entities, or a clearly missing chain; a same_event chain of different events; a relation without a real cue.
For EACH document write ${W}/check/<doc>.json with the Write tool (also when it has no flags): {"doc_id": "<doc>", "flags": [{"part": "temporal|modal|missing_strength|coref|same_event|relations", "item": "the link or chain as written", "problem": "<= 20 words", "proposed": "the corrected link or chain, or ''"}]}
Modal links from author need no check unless the text attributes the event to someone. Write no other file. Return {"n": total flags, "flagged": [ids of documents with flags]}.`
}

function judgePrompt(docs) {
  const doc = '<doc>'
  return `You are the independent judge, with the final say, of the document-level annotations of the English documents ${docs.join(', ')}; do each in turn. A checker flagged some links.
Rules: ${SHEET}. Text and nodes: "view" in ${W}/packets/${doc}.json. Annotation: ${W}/annotate/${doc}.json (assembled view: ${W}/assembled/${doc}.json). Flags: ${W}/check/${doc}.json.
First keep a copy: cd ${ROOT} && cp ${W}/annotate/${doc}.json ${W}/annotate/${doc}.before_judge.json
For each flag decide "fix" (the checker is right: apply its correction or a better one) or "keep" (the annotation was right), judging against the text and the rules, not the annotator or the checker.
Write the corrected annotation over ${W}/annotate/${doc}.json (same format), then run: ${ASSEMBLE}  and fix until PASS.
Write your decisions to ${W}/judge/<doc>.json: {"doc_id": "<doc>", "decisions": [{"flag": <index>, "decision": "fix|keep", "reason": "<= 15 words"}]}
(<doc> stands for each document id.) Write no other files. Return the total number of fixes.`
}

const F = { type: 'object', properties: { n: { type: 'number' }, flagged: { type: 'array', items: { type: 'string' } } }, required: ['n', 'flagged'] }
const N = { type: 'object', properties: { n: { type: 'number' } }, required: ['n'] }
const groups = args.groups
log(`${groups.flat().length} documents in ${groups.length} groups`)
const res = await pipeline(
  groups,
  g => agent(annotatePrompt(g), { label: `annotate ${g.join(',')}`, phase: 'Annotate', model: 'sonnet', schema: N }),
  (_, g) => agent(checkPrompt(g), { label: `check ${g.join(',')}`, phase: 'Check', model: 'haiku', effort: 'low', schema: F }),
  (c, g) => {
    const flagged = c ? g.filter(d => (c.flagged || []).includes(d)) : []
    return flagged.length
      ? agent(judgePrompt(flagged), { label: `judge ${flagged.join(',')}`, phase: 'Judge', model: 'sonnet', schema: N })
          .then(j => ({ group: g, flags: c.n, judged: flagged, fixes: j ? j.n : null }))
      : ({ group: g, flags: c ? c.n : null, judged: [], fixes: 0 })
  },
)
return res.map((r, i) => r || { group: groups[i], failed: true })
