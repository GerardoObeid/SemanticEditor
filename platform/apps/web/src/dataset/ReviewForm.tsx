import { useState } from "react";
import {
  REVIEW_ERROR_KINDS,
  type CreateReviewComment,
  type DatasetDocument,
  type DatasetSentence,
  type ReviewError,
} from "@semproj/contracts";
import { useCreateReviewComment, useDeleteReviewComment, useMyReviewComments } from "../lib/hooks";

// "CC-BY-SA-4.0" -> "CC BY-SA 4.0", "CDLA-Sharing-1.0" -> "CDLA-Sharing 1.0".
export function niceLicence(id: string): string {
  return id.replace(/^CC-(BY(?:-SA)?)-(\d\.\d)/, "CC $1 $2").replace(/-(\d\.\d)$/, " $1");
}

// One mark in the form: a kind is ticked, then it gets a severity, a guideline id, a short note and
// where it applies. "Sense" also takes the frame the reviewer suggests.
type Mark = {
  severity: "major" | "minor";
  rule: string;
  what: string;
  suggestedFrame: string;
  node: string; // a node id of the sentence, or "" for the whole sentence
};
const EMPTY_MARK: Mark = { severity: "major", rule: "", what: "", suggestedFrame: "", node: "" };

// Comment on one dataset sentence. Nothing here changes the dataset: the comment is kept with the
// reviewer's name, an administrator decides on it later (Review page).
export function ReviewForm({
  doc,
  sentence,
  flaggedAlignments,
  onSaved,
}: {
  doc: DatasetDocument;
  sentence: DatasetSentence;
  flaggedAlignments: string[]; // nodes whose alignment the reviewer ticked in the alignment table
  onSaved: () => void;
}) {
  const mine = useMyReviewComments(sentence.uid);
  const create = useCreateReviewComment();
  const remove = useDeleteReviewComment();
  const [marks, setMarks] = useState<Record<string, Mark>>({});
  const [comment, setComment] = useState("");
  const [proposed, setProposed] = useState("");
  const [saved, setSaved] = useState(false);
  const model = doc.origin === "model";

  const toggle = (kind: string, on: boolean) =>
    setMarks((prev) => {
      const next = { ...prev };
      if (on) next[kind] = { ...EMPTY_MARK };
      else delete next[kind];
      return next;
    });
  const patch = (kind: string, change: Partial<Mark>) =>
    setMarks((prev) => ({ ...prev, [kind]: { ...prev[kind]!, ...change } }));

  const targetOf = (nodeId: string): ReviewError["target"] => {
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

  const submit = () => {
    const errors: ReviewError[] = Object.entries(marks).map(([kind, m]) => ({
      kind,
      severity: m.severity,
      ...(m.rule.trim() ? { rule: m.rule.trim() } : {}),
      ...(m.what.trim() ? { what: m.what.trim() } : {}),
      ...(kind === "sense" && m.suggestedFrame.trim()
        ? { suggestedFrame: m.suggestedFrame.trim() }
        : {}),
      ...(m.node ? { target: targetOf(m.node) } : {}),
    }));
    // Alignments ticked in the table become alignment marks, one per node.
    for (const node of flaggedAlignments) {
      errors.push({ kind: "alignment", severity: "major", target: targetOf(node) });
    }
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
        setMarks({});
        setComment("");
        setProposed("");
        setSaved(true);
        onSaved();
      },
    });
  };

  const mineHere = mine.data ?? [];
  return (
    <section className="review-box" aria-labelledby={`review-${sentence.uid}`}>
      <h4 id={`review-${sentence.uid}`}>Comments on this sentence</h4>
      {mineHere.length > 0 && (
        <ul className="review-mine">
          {mineHere.map((c) => (
            <li key={c.id}>
              <span className={`review-status status-${c.status}`}>{c.status}</span>{" "}
              {c.errors.map((e) => e.kind).join(", ") || "comment"}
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
      {saved && (
        <p className="note" role="status">
          Comment saved. An administrator will review it.
        </p>
      )}
      <form
        className="review-form"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <p className="note">
          Tick what is wrong in this graph. Your comment is saved with your name and is not applied
          to the dataset.
          {flaggedAlignments.length > 0 &&
            ` Alignments you ticked: ${flaggedAlignments.join(", ")}.`}
        </p>
        <fieldset>
          <legend>What is wrong</legend>
          <div className="review-kinds">
            {REVIEW_ERROR_KINDS.map(({ kind, label }) => (
              <div key={kind} className={marks[kind] ? "review-kind on" : "review-kind"}>
                <label>
                  <input
                    type="checkbox"
                    checked={Boolean(marks[kind])}
                    onChange={(e) => {
                      setSaved(false);
                      toggle(kind, e.target.checked);
                    }}
                  />
                  {label}
                </label>
                {marks[kind] && (
                  <div className="review-mark">
                    <label>
                      Severity
                      <select
                        value={marks[kind]!.severity}
                        onChange={(e) =>
                          patch(kind, { severity: e.target.value as "major" | "minor" })
                        }
                      >
                        <option value="major">major</option>
                        <option value="minor">minor</option>
                      </select>
                    </label>
                    <label>
                      Where
                      <select
                        value={marks[kind]!.node}
                        onChange={(e) => patch(kind, { node: e.target.value })}
                      >
                        <option value="">whole sentence</option>
                        {sentence.nodes
                          .filter((n) => n.kind !== "attribute")
                          .map((n) => (
                            <option key={n.id} value={n.id}>
                              {n.id} · {n.label}
                            </option>
                          ))}
                      </select>
                    </label>
                    <label>
                      Guideline
                      <input
                        value={marks[kind]!.rule}
                        maxLength={20}
                        placeholder="e.g. C11"
                        onChange={(e) => patch(kind, { rule: e.target.value })}
                      />
                    </label>
                    {kind === "sense" && (
                      <label>
                        Better frame
                        <input
                          value={marks[kind]!.suggestedFrame}
                          maxLength={60}
                          placeholder="e.g. check-08"
                          onChange={(e) => patch(kind, { suggestedFrame: e.target.value })}
                        />
                      </label>
                    )}
                    <label className="review-wide">
                      Note
                      <input
                        value={marks[kind]!.what}
                        maxLength={300}
                        onChange={(e) => patch(kind, { what: e.target.value })}
                      />
                    </label>
                  </div>
                )}
              </div>
            ))}
          </div>
        </fieldset>
        <label className="review-field">
          Comment
          <textarea
            value={comment}
            maxLength={4000}
            rows={3}
            onChange={(e) => setComment(e.target.value)}
          />
        </label>
        <details className="review-propose">
          <summary>Propose a corrected graph (optional)</summary>
          <p className="note">
            Paste the whole sentence graph in PENMAN. It is kept as a proposal and checked by the
            dataset team before it is used.
          </p>
          {sentence.penman && (
            <button
              type="button"
              className="text-button"
              onClick={() => setProposed(sentence.penman ?? "")}
            >
              Start from the current graph
            </button>
          )}
          <textarea
            value={proposed}
            rows={8}
            spellCheck={false}
            className="review-penman"
            onChange={(e) => setProposed(e.target.value)}
          />
        </details>
        {create.isError && <p className="error-text">{(create.error as Error).message}</p>}
        <div className="review-actions">
          <button type="submit" className="button primary small" disabled={create.isPending}>
            Save comment
          </button>
          <button
            type="button"
            className="button small"
            onClick={() => {
              setMarks({});
              setComment("");
              setProposed("");
              onSaved();
            }}
          >
            Clear
          </button>
        </div>
      </form>
    </section>
  );
}
