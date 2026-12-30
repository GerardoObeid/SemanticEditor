import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { CreateReviewComment, GateResult, ReviewError, Suspect } from "@semproj/contracts";
import { PenmanView } from "../app/LandingDemoGraph";
import { compactPenman, formatPenman } from "../graph/format-penman";
import { setConcept, setRole } from "../graph/penman-edit";
import {
  useCreateReviewComment,
  useGate,
  useSuspectOk,
  useSuspects,
  useUndoSuspectOk,
} from "../lib/hooks";
import { gateLines } from "./gate-words";
import { HighlightedText } from "./HighlightedText";

// The "To check" list: places where the data was found doubtful, one at a time. They are suspects,
// not confirmed errors, so "it is fine as it is" is as easy as fixing. A fix is sent as a normal
// review comment with the whole corrected graph; nothing is written to the dataset.

const SOURCE_LABEL: Record<string, string> = {
  role_doubt: "A role two judges disagreed on",
  no_sense: "A node with no sense assigned",
  blind_judge: "A judge's note",
  missing_number: "A number not found in the graph",
  gold_review: "Found in the gold review",
};
const KIND_OK = new Set([
  "sense",
  "role",
  "noncore",
  "missing",
  "extra",
  "structure",
  "aspect_modal",
  "neg_num_date",
  "entity",
  "other",
  "alignment",
  "doc_coref",
  "text",
]);
const rank = (s: Suspect) => (s.severity === "major" ? 0 : s.severity === "minor" ? 1 : 2);

type Target = {
  type?: string;
  var?: string;
  concept?: string;
  role?: string;
  target_var?: string;
  tokens?: [number, number];
};
type Option = { key: string; label: string; graph: string };

export function CheckPage() {
  const list = useSuspects();
  const [show, setShow] = useState<"open" | "decided" | "outdated">("open");
  const [source, setSource] = useState("");
  const [skipped, setSkipped] = useState<string[]>([]);
  const [index, setIndex] = useState(0);
  const [lastFine, setLastFine] = useState<Suspect | null>(null);
  const undoFine = useUndoSuspectOk();

  const items = useMemo(() => {
    const all = (list.data?.items ?? []).filter(
      (s) => s.state === show && (!source || s.source === source),
    );
    return [...all].sort(
      (a, b) =>
        Number(skipped.includes(a.id)) - Number(skipped.includes(b.id)) ||
        rank(a) - rank(b) ||
        a.docId.localeCompare(b.docId) ||
        a.sentenceId.localeCompare(b.sentenceId),
    );
  }, [list.data, show, source, skipped]);
  useEffect(() => setIndex(0), [show, source]);
  const current = items[Math.min(index, items.length - 1)] ?? null;
  const counts = list.data?.counts;

  return (
    <div className="check-page">
      <h1>To check</h1>
      <p className="lede">
        Places where the data may be wrong, found by judges and rules. They are suspects, not
        errors: leave what is fine as it is and correct what is not. Corrections go to an
        administrator as review comments; the dataset itself is not changed here.
      </p>
      {list.isLoading && <p className="note">Loading…</p>}
      {list.isError && <p className="error-text">{(list.error as Error).message}</p>}
      {counts && (
        <div className="check-bar">
          <span className="check-count">
            {show === "open" ? counts.open : show === "decided" ? counts.decided : counts.outdated}{" "}
            {show === "open" ? "to check" : show === "decided" ? "answered" : "outdated"}
          </span>
          <label>
            <span className="sr-only">Show</span>
            <select value={show} onChange={(e) => setShow(e.target.value as typeof show)}>
              <option value="open">To check ({counts.open})</option>
              <option value="decided">Answered ({counts.decided})</option>
              <option value="outdated">Outdated ({counts.outdated})</option>
            </select>
          </label>
          <label>
            <span className="sr-only">Type</span>
            <select value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="">All types</option>
              {Object.entries(counts.bySource).map(([k, n]) => (
                <option key={k} value={k}>
                  {SOURCE_LABEL[k] ?? k} ({n})
                </option>
              ))}
            </select>
          </label>
          <span className="check-nav">
            <button
              type="button"
              className="icon-button"
              aria-label="Previous case"
              disabled={index <= 0}
              onClick={() => setIndex(index - 1)}
            >
              ‹
            </button>
            <span className="note">
              {items.length === 0 ? 0 : Math.min(index, items.length - 1) + 1} of {items.length}
            </span>
            <button
              type="button"
              className="icon-button"
              aria-label="Next case"
              disabled={index >= items.length - 1}
              onClick={() => setIndex(index + 1)}
            >
              ›
            </button>
          </span>
        </div>
      )}
      {list.data && !current && (
        <p className="note">
          {show === "open" ? "Nothing left to check here. " : "Nothing in this list. "}
          {show === "open" && counts && counts.outdated > 0
            ? `${counts.outdated} are outdated because the graph changed since they were raised.`
            : ""}
        </p>
      )}
      {lastFine && (
        <p className="check-undo" role="status">
          Marked as fine: {lastFine.sentenceId}.{" "}
          <button
            type="button"
            className="text-button"
            disabled={undoFine.isPending}
            onClick={() => undoFine.mutate(lastFine.id, { onSuccess: () => setLastFine(null) })}
          >
            Undo
          </button>
        </p>
      )}
      {current && (
        <SuspectCard
          key={current.id}
          suspect={current}
          readOnly={show !== "open"}
          onSkip={() => {
            setSkipped((prev) => [...prev, current.id]);
            setIndex(0);
          }}
          onFine={setLastFine}
        />
      )}
    </div>
  );
}

function SuspectCard({
  suspect: s,
  readOnly,
  onSkip,
  onFine,
}: {
  suspect: Suspect;
  readOnly: boolean;
  onSkip: () => void;
  onFine: (s: Suspect) => void;
}) {
  const undo = useUndoSuspectOk();
  const gate = useGate();
  const create = useCreateReviewComment();
  const ok = useSuspectOk();
  const [editing, setEditing] = useState<string | null>(null);
  const [result, setResult] = useState<GateResult | null>(null);
  const [pending, setPending] = useState<string | null>(null); // a graph waiting for "Save anyway"
  const [error, setError] = useState<string | null>(null);
  const target = (s.targets[0] ?? null) as Target | null;
  const mark = target?.var ?? target?.target_var ?? null;
  const current = s.currentGraph ?? "";

  const options: Option[] = useMemo(() => {
    const out: Option[] = s.proposals.map((p, i) => ({
      key: `p${i}`,
      label: `Proposed by ${p.by}`,
      graph: p.graph,
    }));
    if (out.length === 0) {
      for (const [i, sg] of s.suggestions.entries()) {
        let graph: string | null = null;
        let label = "";
        if (sg.action === "set_frame" && target?.var) {
          graph = setConcept(current, target.var, String(sg.frame));
          label = `Change the sense to ${String(sg.frame)}`;
        } else if (sg.action === "set_role" && target?.target_var && target.role) {
          graph = target.var
            ? setRole(current, target.var, target.target_var, target.role, String(sg.role))
            : null;
          label = `Change the role to ${String(sg.role)}`;
        }
        if (graph && graph !== current) out.push({ key: `s${i}`, label, graph });
      }
    }
    return out;
  }, [s, target, current]);

  const busy = gate.isPending || create.isPending || ok.isPending;

  const send = async (graph: string, force = false) => {
    setError(null);
    try {
      const check = await gate.mutateAsync({
        oldGraph: current,
        newGraph: graph,
        text: s.text,
        docId: s.docId,
      });
      setResult(check);
      if (!check.ok) {
        setEditing(graph);
        return;
      }
      if (check.lostLinks.length > 0 && !force) {
        setPending(graph);
        setEditing(null);
        return;
      }
      const errors: ReviewError[] = [
        {
          kind: KIND_OK.has(s.kind) ? s.kind : "other",
          severity: s.severity === "minor" ? "minor" : "major",
          what: s.what.slice(0, 300),
          ...(target
            ? {
                target: {
                  type: target.type === "edge" ? "edge" : "node",
                  var: target.var,
                  concept: target.concept,
                  role: target.role,
                  targetVar: target.target_var,
                  tokens: target.tokens,
                },
              }
            : {}),
          ...(s.suggestions.find((x) => x.action === "set_frame")
            ? { suggestedFrame: String(s.suggestions.find((x) => x.action === "set_frame")!.frame) }
            : {}),
        } as ReviewError,
      ];
      const input: CreateReviewComment = {
        datasetVersion: s.datasetVersion as CreateReviewComment["datasetVersion"],
        set: s.datasetVersion === "v3/expansion" ? "model_output" : "reviewed",
        docId: s.docId,
        sentenceId: s.sentenceId,
        sentenceText: s.text,
        graph: current,
        errors,
        comment: "",
        proposedGraph: graph,
        suspectId: s.id,
      };
      await create.mutateAsync(input);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const view = (graph: string, mark?: string | null) => (
    <PenmanView code={compactPenman(formatPenman(graph))} highlight={mark ?? undefined} />
  );

  return (
    <article className="check-card">
      <header>
        <p className="check-source">
          {SOURCE_LABEL[s.source] ?? s.source}
          {s.severity ? ` · ${s.severity}` : ""}
          {s.state === "decided"
            ? ` · you answered: ${s.myAnswer === "fixed" ? "corrected" : "it is fine"}`
            : ""}
          {s.state === "outdated" ? " · the graph changed since this was raised" : ""}
        </p>
        <h2>{s.what}</h2>
      </header>

      <HighlightedText
        text={s.text}
        tokens={s.tokens}
        start={target?.tokens?.[0]}
        end={target?.tokens?.[1]}
      />
      <p className="note">
        <Link to={`/dataset/${s.docId}`}>{s.sentenceId}</Link> · {s.datasetVersion}
        {s.heldBecause ? ` · held back because: ${s.heldBecause}` : ""}
      </p>

      {s.opinions.length > 0 && (
        <ul className="check-opinions" aria-label="Opinions">
          {s.opinions.map((o, i) => (
            <li key={i}>
              <strong>{String(o.by)}</strong>:{" "}
              {o.decision === "fix"
                ? "should change"
                : o.decision === "ok"
                  ? "fine as it is"
                  : "not sure"}
              {o.why ? `. ${String(o.why)}` : ""}
            </li>
          ))}
        </ul>
      )}

      {s.state !== "outdated" && (
        <div className="check-graphs">
          <section>
            <h3>Now</h3>
            {current ? view(current, mark) : <p className="note">No graph.</p>}
          </section>
          {options.map((o) => (
            <section key={o.key}>
              <h3>{o.label}</h3>
              <ChangeLines before={current} after={o.graph} />
              {view(o.graph, mark)}
              {!readOnly && (
                <div className="check-actions">
                  <button
                    type="button"
                    className="button primary small"
                    disabled={busy}
                    onClick={() => send(o.graph)}
                  >
                    Use this
                  </button>
                  <button
                    type="button"
                    className="button small"
                    disabled={busy}
                    onClick={() => {
                      setResult(null);
                      setEditing(formatPenman(o.graph));
                    }}
                  >
                    Edit it first
                  </button>
                </div>
              )}
            </section>
          ))}
        </div>
      )}

      {editing !== null && (
        <section className="check-edit" aria-label="Edit the graph">
          <textarea
            value={editing}
            rows={10}
            spellCheck={false}
            className="review-penman"
            aria-label="The corrected graph in PENMAN"
            onChange={(e) => setEditing(e.target.value)}
          />
          <div className="check-actions">
            <button
              type="button"
              className="button primary small"
              disabled={busy || editing.trim() === current.trim()}
              onClick={() => send(editing)}
            >
              Check and send
            </button>
            <button type="button" className="button small" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </section>
      )}

      {result && !result.ok && (
        <div className="check-gate" role="alert">
          <strong>It cannot be sent yet.</strong>{" "}
          {result.reason && <pre className="gate-reason">{result.reason}</pre>}
          {gateLines(result.reason, result.issues).length > 0 && (
            <ul>
              {gateLines(result.reason, result.issues).map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {result && result.ok && result.warnings.length > 0 && (
        <p className="note">Notes from the gate: {result.warnings.join(", ")}.</p>
      )}
      {pending !== null && result && (
        <div className="check-gate warn" role="alert">
          <strong>Some nodes disappear and document-level links name them:</strong>
          <ul>
            {result.lostLinks.map((l) => (
              <li key={l.variable}>
                {l.variable}: {l.links.join(", ")}
              </li>
            ))}
          </ul>
          <div className="check-actions">
            <button
              type="button"
              className="button small"
              disabled={busy}
              onClick={() => {
                const graph = pending;
                setPending(null);
                void send(graph, true);
              }}
            >
              Send anyway
            </button>
            <button type="button" className="button small" onClick={() => setPending(null)}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {error && <p className="error-text">{error}</p>}

      {s.state === "decided" && s.myAnswer === "ok" && (
        <footer className="check-footer">
          <button
            type="button"
            className="button small"
            disabled={undo.isPending}
            onClick={() => undo.mutate(s.id)}
          >
            Take back my answer
          </button>
          <span className="note">
            The case goes back to the list. It only works until the answers are exported.
          </span>
        </footer>
      )}
      {!readOnly && s.state === "open" && (
        <footer className="check-footer">
          <button
            type="button"
            className="button small"
            disabled={busy}
            onClick={() => ok.mutate(s.id, { onSuccess: () => onFine(s) })}
          >
            It is fine as it is
          </button>
          <button type="button" className="button small" disabled={busy} onClick={onSkip}>
            Skip
          </button>
          {options.length === 0 && current && editing === null && (
            <button
              type="button"
              className="button small"
              onClick={() => {
                setResult(null);
                setEditing(formatPenman(current));
              }}
            >
              Write the corrected graph
            </button>
          )}
        </footer>
      )}
    </article>
  );
}

// The lines that differ between two graphs, so the change can be read in a glance.
function ChangeLines({ before, after }: { before: string; after: string }) {
  const lines = (g: string) =>
    formatPenman(g)
      .split("\n")
      .map((l) => l.trim());
  const was = new Set(lines(before));
  const now = new Set(lines(after));
  const removed = [...was].filter((l) => !now.has(l));
  const added = [...now].filter((l) => !was.has(l));
  if (removed.length === 0 && added.length === 0) return null;
  return (
    <ul className="change-lines" aria-label="What changes">
      {removed.map((l) => (
        <li key={`r${l}`} className="del">
          − {l}
        </li>
      ))}
      {added.map((l) => (
        <li key={`a${l}`} className="add">
          + {l}
        </li>
      ))}
    </ul>
  );
}
