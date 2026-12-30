import { useEffect, useMemo, useState } from "react";
import { REVIEW_ERROR_KINDS, type DatasetSentence, type Frame } from "@semproj/contracts";
import { useFrames } from "../lib/hooks";

// What a reviewer needs to judge one node: the frame it carries with the roles it uses in this graph,
// the other candidates (the rolesets of its lemma first, then the nearest in meaning to the words it is
// aligned to), and one place to report a problem with it.

const NODE_KINDS = [
  "sense",
  "role",
  "noncore",
  "alignment",
  "aspect_modal",
  "neg_num_date",
  "entity",
  "extra",
  "other",
];
const LABEL = new Map<string, string>(REVIEW_ERROR_KINDS.map((k) => [k.kind, k.label]));

export function rolesUsedBy(sentence: DatasetSentence, node: string): string[] {
  const used = new Set<string>();
  for (const e of sentence.edges) {
    if (e.from === node) {
      const m = /^:(ARG\d)$/.exec(e.role);
      if (m) used.add(m[1]!);
    } else if (e.to === node) {
      const m = /^:(ARG\d)-of$/.exec(e.role);
      if (m) used.add(m[1]!);
    }
  }
  return [...used].sort();
}

export function NodeInspector({
  sentence,
  nodeId,
  canReview,
  onReport,
  onRelabel,
}: {
  sentence: DatasetSentence;
  nodeId: string;
  canReview: boolean;
  onReport: (kind: string, suggestedFrame?: string) => void;
  onRelabel: (child: string, from: string, to: string) => boolean; // false: the relation was not found
}) {
  const node = sentence.nodes.find((n) => n.id === nodeId);
  const aligned = sentence.alignments?.find((a) => a.node === nodeId);
  const span = aligned?.words ?? "";
  const concept = node?.label ?? "";
  const sense = /^(.+)-(\d{2,3})$/.exec(concept);
  const lemma = sense ? (sense[1] ?? "").toLowerCase() : "";
  const [typed, setTyped] = useState("");
  const [asked, setAsked] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const [relabelNote, setRelabelNote] = useState<string | null>(null);
  useEffect(() => {
    setTyped(span);
    setAsked(span);
    setPicked(null);
    setRelabelNote(null);
  }, [nodeId, span]);
  const frames = useFrames(lemma, asked);
  const used = useMemo(() => rolesUsedBy(sentence, nodeId), [sentence, nodeId]);
  const coreEdges = sentence.edges.filter((e) => e.from === nodeId && /^:ARG\d$/.test(e.role));

  const byLemma = frames.data?.candidates ?? [];
  const semantic = (frames.data?.semantic ?? []).filter((f) => !byLemma.some((c) => c.id === f.id));
  const all: Frame[] = [...byLemma, ...semantic];
  const current = all.find((f) => f.id === concept) ?? null;
  const shown = all.find((f) => f.id === (picked ?? concept)) ?? current ?? all[0] ?? null;
  if (!node) return <p className="note">Pick a node in the graph or the alignment table.</p>;

  return (
    <div className="inspector">
      <header>
        <h4>{concept}</h4>
        <p className="note">
          {nodeId} · {node.kind}
          {span ? ` · “${span}”` : " · no word"}
        </p>
        {used.length > 0 && (
          <p className="note">
            Roles it uses here: <strong>{used.join(", ")}</strong>
          </p>
        )}
      </header>

      {lemma ? (
        <>
          {sense?.[2] === "00" && (
            <p className="note">
              No sense assigned. {byLemma.length > 0 ? "Candidates below." : ""}
            </p>
          )}
          {frames.isLoading && <p className="note">Looking up…</p>}
          {frames.isError && <p className="error-text">The frame service is not running.</p>}
          {frames.data && all.length === 0 && (
            <p className="note">No roleset is listed for “{lemma}”.</p>
          )}
          {all.length > 0 && (
            <ul className="frame-pick" aria-label="Candidate frames">
              {all.map((f) => (
                <li key={f.id}>
                  <button
                    type="button"
                    className={f.id === shown?.id ? "on" : undefined}
                    aria-pressed={f.id === shown?.id}
                    onClick={() => setPicked(f.id)}
                  >
                    <strong>{f.id}</strong>
                    <span>{f.name}</span>
                    {f.id === concept && <em>in the graph</em>}
                    {f.score !== undefined && <em>{f.score.toFixed(2)}</em>}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <form
            className="inspector-search"
            onSubmit={(e) => {
              e.preventDefault();
              setAsked(typed.trim());
            }}
          >
            <input
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder="Search by meaning"
              aria-label="Search PropBank frames by meaning"
            />
          </form>
          {shown && (
            <section className="frame-detail" aria-label={`Roles of ${shown.id}`}>
              <h5>
                {shown.id} <span>{shown.name}</span>
              </h5>
              <dl>
                {Object.entries(shown.roles).map(([role, text]) => (
                  <div key={role} className={used.includes(role) ? "used" : undefined}>
                    <dt>{role}</dt>
                    <dd>{text}</dd>
                    {used.includes(role) && <span className="role-mark">used here</span>}
                  </div>
                ))}
              </dl>
              {used.filter((r) => !(r in shown.roles)).length > 0 && (
                <p className="note frame-warn">
                  Used here but not in this frame:{" "}
                  {used.filter((r) => !(r in shown.roles)).join(", ")}
                </p>
              )}
              {shown.aliases.length > 0 && (
                <p className="note">Also written: {[...new Set(shown.aliases)].join(", ")}</p>
              )}
              {canReview && shown.id !== concept && (
                <button
                  type="button"
                  className="button small"
                  onClick={() => onReport("sense", shown.id)}
                >
                  Suggest {shown.id}
                </button>
              )}
            </section>
          )}
        </>
      ) : (
        <p className="note">This node is not a predicate, so it carries no PropBank frame.</p>
      )}

      {canReview && coreEdges.length > 0 && (
        <section className="inspector-roles" aria-label="Change a role">
          <h5>Change a role</h5>
          <ul>
            {coreEdges.map((e) => (
              <li key={`${e.to}-${e.role}`}>
                <span>
                  {sentence.nodes.find((n) => n.id === e.to)?.label ?? e.to} <em>({e.to})</em>
                </span>
                <select
                  aria-label={`Role of ${e.to}`}
                  value={e.role.replace(/^:/, "")}
                  onChange={(ev) =>
                    setRelabelNote(
                      onRelabel(e.to, e.role, ev.target.value)
                        ? null
                        : "That relation could not be found in the graph text, so nothing was changed. Edit the corrected graph by hand.",
                    )
                  }
                >
                  {["ARG0", "ARG1", "ARG2", "ARG3", "ARG4", "ARG5"].map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </li>
            ))}
          </ul>
          {relabelNote && <p className="note frame-warn">{relabelNote}</p>}
        </section>
      )}

      {canReview && (
        <label className="inspector-report">
          <span className="sr-only">Report a problem with this node</span>
          <select
            value=""
            onChange={(e) => {
              if (e.target.value) onReport(e.target.value);
            }}
          >
            <option value="">Report a problem with this node…</option>
            {NODE_KINDS.map((k) => (
              <option key={k} value={k}>
                {LABEL.get(k)}
              </option>
            ))}
          </select>
        </label>
      )}
    </div>
  );
}
