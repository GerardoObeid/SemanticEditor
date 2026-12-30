import { useState } from "react";
import {
  REVIEW_ERROR_KINDS,
  type CreateReviewComment,
  type DatasetDocument,
  type DatasetSentence,
  type GateResult,
  type ReviewError,
} from "@semproj/contracts";
import {
  useCreateReviewComment,
  useDeleteReviewComment,
  useGate,
  useMyReviewComments,
} from "../lib/hooks";
import { gateLines } from "./gate-words";

// "CC-BY-SA-4.0" -> "CC BY-SA 4.0", "CDLA-Sharing-1.0" -> "CDLA-Sharing 1.0".
export function niceLicence(id: string): string {
  return id.replace(/^CC-(BY(?:-SA)?)-(\d\.\d)/, "CC $1 $2").replace(/-(\d\.\d)$/, " $1");
}

// One problem a reviewer noted. It points at a node, or at the whole sentence (node null). The marks
// are collected while the person reads and sent together as one comment.
export type Mark = {
  id: string;
  kind: string;
  node: string | null;
  suggestedFrame?: string;
  severity: "major" | "minor";
  rule: string;
  what: string;
};

export const newMark = (kind: string, node: string | null, suggestedFrame?: string): Mark => ({
  id: crypto.randomUUID(),
  kind,
  node,
  suggestedFrame,
  severity: "major",
  rule: "",
  what: "",
});

const LABEL = new Map<string, string>(REVIEW_ERROR_KINDS.map((k) => [k.kind, k.label]));
// What can be wrong with the sentence as a whole; node problems are reported from the node.
const SENTENCE_KINDS = ["missing", "structure", "doc_coref", "text", "other"];

// The comment being written for one sentence: the marks, a note, an optional corrected graph.
// Nothing here changes the dataset; the comment is kept with the reviewer's name.
export function ReviewTray({
  doc,
  sentence,
  marks,
  onMarks,
  proposed,
  onProposed,
  onSaved,
}: {
  doc: DatasetDocument;
  sentence: DatasetSentence;
  marks: Mark[];
  onMarks: (next: Mark[]) => void;
  proposed: string; // the corrected graph being built (edits made from the node panel land here)
  onProposed: (graph: string) => void;
  onSaved: () => void;
}) {
  const mine = useMyReviewComments(sentence.uid);
  const create = useCreateReviewComment();
  const remove = useDeleteReviewComment();
  const [comment, setComment] = useState("");
  const gate = useGate();
  const [gateResult, setGateResult] = useState<GateResult | null>(null);
  const [confirmLoss, setConfirmLoss] = useState(false);
  const [saved, setSaved] = useState(false);
  const model = doc.origin === "model";

  const patch = (id: string, change: Partial<Mark>) =>
    onMarks(marks.map((m) => (m.id === id ? { ...m, ...change } : m)));

  const targetOf = (nodeId: string | null): ReviewError["target"] => {
    if (!nodeId) return undefined;
    const node = sentence.nodes.find((n) => n.id === nodeId);
    const aligned = sentence.alignments?.find((a) => a.node === nodeId);
    return {
      type: "node",
      var: nodeId,
      concept: node?.label,
      ...(aligned && aligned.start > 0
        ? { tokens: [aligned.start, aligned.end] as [number, number] }
        : {}),
    };
  };

  const send = () => {
    const errors: ReviewError[] = marks.map((m) => ({
      kind: m.kind,
      severity: m.severity,
      ...(m.rule.trim() ? { rule: m.rule.trim() } : {}),
      ...(m.what.trim() ? { what: m.what.trim() } : {}),
      ...(m.kind === "sense" && m.suggestedFrame ? { suggestedFrame: m.suggestedFrame } : {}),
      ...(m.node ? { target: targetOf(m.node) } : {}),
    }));
    const input: CreateReviewComment = {
      datasetVersion: model ? "v3/expansion" : "v3/reviewed",
      set: model ? "model_output" : "reviewed",
      docId: doc.id,
      sentenceId: sentence.uid,
      sentenceText: sentence.text,
      graph: sentence.penman,
      errors,
      comment,
      proposedGraph: proposed.trim() || null,
    };
    create.mutate(input, {
      onSuccess: () => {
        setComment("");
        onProposed("");
        setGateResult(null);
        setConfirmLoss(false);
        setSaved(true);
        onSaved();
      },
    });
  };

  // A corrected graph goes through the project gate first; what it cannot pass is shown, and nodes
  // that disappear while document-level links name them need a second click.
  const submit = () => {
    if (!proposed.trim() || !sentence.penman) return send();
    gate.mutate(
      { oldGraph: sentence.penman, newGraph: proposed.trim(), text: sentence.text, docId: doc.id },
      {
        onSuccess: (result) => {
          setGateResult(result);
          if (!result.ok) return;
          if (result.lostLinks.length > 0 && !confirmLoss) return setConfirmLoss(true);
          send();
        },
      },
    );
  };

  const label = (m: Mark) => {
    const node = m.node ? sentence.nodes.find((n) => n.id === m.node) : null;
    return (
      <>
        <strong>{LABEL.get(m.kind) ?? m.kind}</strong>
        {node ? ` · ${node.label} (${node.id})` : " · whole sentence"}
        {m.suggestedFrame ? ` → ${m.suggestedFrame}` : ""}
      </>
    );
  };

  const mineHere = mine.data ?? [];
  return (
    <section className="review-box" aria-label="Your comment on this sentence">
      {mineHere.length > 0 && (
        <ul className="review-mine">
          {mineHere.map((c) => (
            <li key={c.id}>
              <span className={`review-status status-${c.status}`}>{c.status}</span>{" "}
              {c.errors.map((e) => LABEL.get(e.kind) ?? e.kind).join(", ") || "comment"}
              {c.comment ? `: ${c.comment}` : ""}
              {c.status === "open" && (
                <button
                  type="button"
                  className="text-button"
                  onClick={() => remove.mutate(c.id)}
                  disabled={remove.isPending}
                >
                  Delete
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      <form
        className="review-tray"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <div className="tray-head">
          <strong>Your comment</strong>
          <label>
            <span className="sr-only">Report a problem with the whole sentence</span>
            <select
              value=""
              onChange={(e) => {
                if (e.target.value) {
                  setSaved(false);
                  onMarks([...marks, newMark(e.target.value, null)]);
                }
              }}
            >
              <option value="">Problem with the whole sentence…</option>
              {SENTENCE_KINDS.map((k) => (
                <option key={k} value={k}>
                  {LABEL.get(k)}
                </option>
              ))}
            </select>
          </label>
        </div>
        {marks.length === 0 ? (
          <p className="note">
            Pick a node in the graph or the alignment table to check its frame and report what is
            wrong. What you note is collected here.
          </p>
        ) : (
          <ul className="tray-marks">
            {marks.map((m) => (
              <li key={m.id}>
                <div className="tray-mark-line">
                  <span>{label(m)}</span>
                  <button
                    type="button"
                    className="text-button"
                    aria-label="Remove this mark"
                    onClick={() => onMarks(marks.filter((x) => x.id !== m.id))}
                  >
                    ×
                  </button>
                </div>
                <details>
                  <summary>Details</summary>
                  <div className="tray-details">
                    <label>
                      Severity
                      <select
                        value={m.severity}
                        onChange={(e) =>
                          patch(m.id, { severity: e.target.value as Mark["severity"] })
                        }
                      >
                        <option value="major">major</option>
                        <option value="minor">minor</option>
                      </select>
                    </label>
                    <label>
                      Guideline
                      <input
                        value={m.rule}
                        maxLength={20}
                        placeholder="e.g. C11"
                        onChange={(e) => patch(m.id, { rule: e.target.value })}
                      />
                    </label>
                    <label className="tray-wide">
                      Note
                      <input
                        value={m.what}
                        maxLength={300}
                        onChange={(e) => patch(m.id, { what: e.target.value })}
                      />
                    </label>
                  </div>
                </details>
              </li>
            ))}
          </ul>
        )}
        <textarea
          className="tray-note"
          value={comment}
          maxLength={4000}
          rows={2}
          placeholder="Add a note (optional)"
          aria-label="Comment"
          onChange={(e) => setComment(e.target.value)}
        />
        <details className="review-propose" open={proposed.trim() !== "" || undefined}>
          <summary>Corrected graph{proposed.trim() ? " (edited)" : ""}</summary>
          <p className="note">
            Paste the whole sentence graph in PENMAN. It is kept as a proposal and checked by the
            dataset team before it is used.
          </p>
          {sentence.penman && (
            <button
              type="button"
              className="text-button"
              onClick={() => onProposed(sentence.penman ?? "")}
            >
              Start from the current graph
            </button>
          )}
          <textarea
            value={proposed}
            rows={8}
            spellCheck={false}
            className="review-penman"
            onChange={(e) => {
              onProposed(e.target.value);
              setGateResult(null);
              setConfirmLoss(false);
            }}
          />
        </details>
        {gateResult && !gateResult.ok && (
          <div className="check-gate" role="alert">
            <strong>The corrected graph cannot be sent yet.</strong>
            {gateResult.reason && <pre className="gate-reason">{gateResult.reason}</pre>}
            {gateLines(gateResult.reason, gateResult.issues).map((line) => (
              <p key={line}>{line}</p>
            ))}
          </div>
        )}
        {gateResult && gateResult.ok && confirmLoss && (
          <div className="check-gate warn" role="alert">
            <strong>Some nodes disappear and document-level links name them:</strong>
            <ul>
              {gateResult.lostLinks.map((l) => (
                <li key={l.variable}>
                  {l.variable}: {l.links.join(", ")}
                </li>
              ))}
            </ul>
            <p>Press send again to send it anyway.</p>
          </div>
        )}
        {gate.isError && <p className="error-text">{(gate.error as Error).message}</p>}
        {create.isError && <p className="error-text">{(create.error as Error).message}</p>}
        {saved && marks.length === 0 && (
          <p className="note" role="status">
            Saved. An administrator will review it.
          </p>
        )}
        <div className="tray-send">
          <p className="note review-licence">
            Contributions are shared under the same licence as the document (
            {doc.attribution?.releaseLicence
              ? niceLicence(doc.attribution.releaseLicence)
              : "CC BY-SA 4.0; CDLA-Sharing 1.0 for TinyStories documents"}
            ) and credited to you.
          </p>
          <button
            type="submit"
            className="button primary small"
            disabled={
              create.isPending || (marks.length === 0 && !comment.trim() && !proposed.trim())
            }
          >
            {marks.length > 0 ? `Send comment (${marks.length})` : "Send comment"}
          </button>
        </div>
      </form>
    </section>
  );
}
