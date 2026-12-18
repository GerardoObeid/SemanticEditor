import { useEffect, useMemo, useState } from "react";
import type { EditPreview, EditRecord, EditSummary } from "@semproj/contracts";
import { ApiError } from "../lib/api";
import { useApplyEdits, useEditHistory, useUndoEdit } from "../lib/hooks";
import { PenmanView } from "../app/LandingDemoGraph";
import { formatPenman } from "../graph/format-penman";

// What the editor service proposes for a prompt (read-only), one card per change. Each card says in
// one line what changes and why; the full before and after are one click away. The person accepts or
// rejects each change; nothing is applied until they confirm, and only the accepted ones are sent.

type Who = { chosen: string; candidates: string[] };
type GraphDiff = {
  changed?: Array<{ var: string; what: string; from: unknown; to: unknown }>;
  removed_nodes?: string[];
  added_nodes?: Array<{ var: string; concept?: string }>;
} | null;
type PreviewItem = {
  kind?: string;
  index: number;
  op: Record<string, unknown>;
  summary?: EditSummary;
  before: { text: string | null; graph?: string | null };
  after: { text: string | null; graph?: string | null };
  text_patches?: Array<Record<string, unknown>>;
  graph_diff?: GraphDiff;
  report: { ok: boolean; notes: string[] };
  who?: Who;
  already_in_document?: number | null;
};
type ImpactItem = { index: number; var: string; relation?: string; why?: string };
type PreviewEdit = {
  tool: string;
  request: string;
  preview_status: string;
  preview_note?: string | null;
  notes: string[];
  previews: PreviewItem[] | null;
  impact?: { items?: ImpactItem[] };
};
type Decision = "accepted" | "rejected";
type Flat = { key: string; ei: number; pi: number; edit: PreviewEdit; item: PreviewItem };

export function EditPreviewPanel({
  result,
  documentId,
  onClose,
  onRepreview,
}: {
  result: EditPreview;
  documentId: string | null;
  onClose: () => void;
  onRepreview: (prompt: string) => void;
}) {
  const edits = result.edits as unknown as PreviewEdit[];
  const flat: Flat[] = useMemo(
    () =>
      edits.flatMap((edit, ei) =>
        (edit.previews ?? []).map((item, pi) => ({ key: `${ei}:${pi}`, ei, pi, edit, item })),
      ),
    [edits],
  );
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [confirming, setConfirming] = useState(false);
  const apply = useApplyEdits(documentId);
  useEffect(() => {
    setDecisions({});
    setConfirming(false);
    apply.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result]);

  const decide = (key: string, d: Decision | null) =>
    setDecisions((prev) => {
      const next = { ...prev };
      if (d) next[key] = d;
      else delete next[key];
      return next;
    });
  const accepted = flat.filter((f) => decisions[f.key] === "accepted");
  const rejected = flat.filter((f) => decisions[f.key] === "rejected").length;

  const submit = () => {
    const plain = accepted
      .filter((f) => f.item.kind !== "insert")
      .map((f) => ({
        index: f.item.index,
        op: f.item.op,
        text_patches: f.item.text_patches ?? [],
        summary: f.item.summary,
      }));
    // New sentences go in the preview's insert_order so that no position moves under another.
    const order = result.insert_order ?? [];
    const inserts = (
      order.length > 0
        ? order
            .map(([e, k]) => flat.find((f) => f.ei === e && f.pi === k))
            .filter((f): f is Flat => f !== undefined && decisions[f.key] === "accepted")
        : accepted.filter((f) => f.item.kind === "insert")
    ).map((f) => ({
      op: { after: Number(f.item.op.after ?? -1) },
      after: { text: f.item.after.text ?? "" },
      summary: f.item.summary,
    }));
    apply.mutate({
      prompt: result.prompt,
      documentHash: result.document_hash ?? "",
      accepted: plain,
      insertions: inserts,
    });
  };

  const applied = apply.data;
  return (
    <section className="edit-preview" aria-label="Suggested changes">
      <div className="edit-preview-head">
        <span className="prompt-title">Suggested changes</span>
        <span className="prompt-sub">
          {applied
            ? "applied"
            : flat.length > 0
              ? "Nothing changes until you apply the ones you accept"
              : "read-only"}
        </span>
        <button type="button" className="button small" onClick={onClose}>
          Close
        </button>
      </div>
      {result.notes.map((n, i) => (
        <p key={i} className="note">
          {n}
        </p>
      ))}
      {edits.length === 0 && <p className="note">No edit was found for this prompt.</p>}

      {applied && (
        <div className="edit-applied" role="status">
          <p>
            <strong>
              Applied {applied.edit.accepted.length} change
              {applied.edit.accepted.length === 1 ? "" : "s"}.
            </strong>{" "}
            {applied.edit.changes.length} sentence{applied.edit.changes.length === 1 ? "" : "s"}{" "}
            changed. You can go back from the history below.
          </p>
          {applied.edit.warnings.map((w, i) => (
            <p key={i} className="note">
              {w}
            </p>
          ))}
          {applied.review.length > 0 && (
            <p className="note">
              Read again: sentence
              {applied.review.length > 1 ? "s " : " "}
              {[...new Set(applied.review.map((r) => Number(r.index) + 1))].join(", ")} may be
              affected by the change.
            </p>
          )}
        </div>
      )}

      {!applied &&
        edits.map((edit, ei) => {
          const items = flat.filter((f) => f.ei === ei);
          const impact = edit.impact?.items ?? [];
          return (
            <div key={ei} className="edit-group">
              {edit.preview_status !== "ready" && items.length === 0 && (
                <p className="note">
                  {edit.preview_note ??
                    "The sentences are found, but the exact change is not chosen yet, so there is nothing to accept."}
                </p>
              )}
              {items.map((f) => (
                <ChangeCard
                  key={f.key}
                  flat={f}
                  decision={decisions[f.key] ?? null}
                  onDecide={(d) => decide(f.key, d)}
                  onWho={(name) => onRepreview(withName(result.prompt, name))}
                />
              ))}
              {impact.length > 0 && (
                <div className="edit-impact">
                  <div className="edit-change-label">Read these sentences after the change</div>
                  <ul>
                    {impact.slice(0, 6).map((it, i) => (
                      <li key={i}>
                        Sentence {it.index + 1} ({it.var}){it.why ? `: ${it.why}` : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          );
        })}

      {!applied && flat.length > 0 && (
        <div className="edit-apply-bar">
          <span className="note">
            {accepted.length} accepted · {rejected} rejected ·{" "}
            {flat.length - accepted.length - rejected} undecided
          </span>
          {confirming ? (
            <span className="edit-confirm">
              <span>
                Apply {accepted.length} change{accepted.length === 1 ? "" : "s"}? The text and
                graphs change; you can go back from the history.
              </span>
              <button
                type="button"
                className="button primary small"
                onClick={submit}
                disabled={apply.isPending}
              >
                {apply.isPending ? "Applying…" : "Apply"}
              </button>
              <button
                type="button"
                className="button small"
                onClick={() => setConfirming(false)}
                disabled={apply.isPending}
              >
                Cancel
              </button>
            </span>
          ) : (
            <button
              type="button"
              className="button primary small"
              disabled={accepted.length === 0}
              onClick={() => setConfirming(true)}
            >
              Apply {accepted.length > 0 ? accepted.length : ""} accepted
            </button>
          )}
        </div>
      )}
      {apply.isError && (
        <p className="error-text">
          {(apply.error as Error).message}
          {apply.error instanceof ApiError && apply.error.code === "DOCUMENT_CHANGED"
            ? " Close this and preview the edit again."
            : ""}
        </p>
      )}
    </section>
  );
}

// "she" in the prompt becomes the chosen name, so the preview is made again with that person.
function withName(prompt: string, name: string): string {
  const pronoun = /\b(she|he|her|his|him|they|them)\b/i;
  return pronoun.test(prompt) ? prompt.replace(pronoun, name) : `${prompt} (${name})`;
}

function ChangeCard({
  flat,
  decision,
  onDecide,
  onWho,
}: {
  flat: Flat;
  decision: Decision | null;
  onDecide: (d: Decision | null) => void;
  onWho: (name: string) => void;
}) {
  const { item, edit } = flat;
  const summary = item.summary ?? {
    title: `Edit sentence ${item.index + 1}`,
    change: item.after.text ? `${item.before.text ?? ""}  ->  ${item.after.text}` : "graph only",
    why: item.report.notes.join(" "),
  };
  const blocked = !item.report.ok;
  const diff = item.graph_diff;
  const className = ["edit-card", decision ?? "undecided", blocked ? "blocked" : ""].join(" ");
  return (
    <article className={className}>
      <header>
        <h4>{summary.title}</h4>
        {decision && <span className={`edit-state state-${decision}`}>{decision}</span>}
      </header>
      <p className="edit-line">{summary.change}</p>
      {summary.why && <p className="note">{summary.why}</p>}
      {item.who && edit.preview_status === "needs_choice" && item.who.candidates.length > 1 && (
        <label className="edit-who">
          Who is meant?{" "}
          <select value={item.who.chosen} onChange={(e) => onWho(e.target.value)}>
            {item.who.candidates.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
      )}
      {item.already_in_document !== undefined && item.already_in_document !== null && (
        <p className="note">
          Sentence {item.already_in_document + 1} already says something very close.
        </p>
      )}
      {blocked && (
        <p className="error-text">This change cannot be applied: {item.report.notes.join(" ")}</p>
      )}
      <div className="edit-actions">
        {decision === "rejected" ? (
          <button type="button" className="button small" onClick={() => onDecide(null)}>
            Undo reject
          </button>
        ) : (
          <>
            <button
              type="button"
              className={decision === "accepted" ? "button primary small" : "button small"}
              aria-pressed={decision === "accepted"}
              disabled={blocked}
              onClick={() => onDecide(decision === "accepted" ? null : "accepted")}
            >
              {decision === "accepted" ? "Accepted" : "Accept"}
            </button>
            <button type="button" className="button small" onClick={() => onDecide("rejected")}>
              Reject
            </button>
          </>
        )}
        <details className="edit-full">
          <summary>Show the full change</summary>
          {item.before.text !== null && <div className="edit-before">{item.before.text}</div>}
          {item.after.text !== null && <div className="edit-after">{item.after.text}</div>}
          {diff &&
          (diff.changed?.length || diff.removed_nodes?.length || diff.added_nodes?.length) ? (
            <ul className="edit-diff">
              {diff.changed?.map((c, i) => (
                <li key={i}>
                  {c.var}: {c.what.replace(/^:/, "")} {String(c.from)} → {String(c.to)}
                </li>
              ))}
              {diff.removed_nodes?.map((v) => (
                <li key={`r${v}`}>removed {v}</li>
              ))}
              {diff.added_nodes?.map((n) => (
                <li key={`a${n.var}`}>
                  added {n.var}
                  {n.concept ? ` (${n.concept})` : ""}
                </li>
              ))}
            </ul>
          ) : null}
          {item.report.notes.map((n, i) => (
            <p key={i} className="note">
              {n}
            </p>
          ))}
        </details>
      </div>
    </article>
  );
}

// The steps applied to the document, newest first. Each can be undone: the document goes back to
// how it was before that step (the steps after it are undone too).
export function EditHistory({ documentId }: { documentId: string | null }) {
  const history = useEditHistory(documentId);
  const undo = useUndoEdit(documentId);
  const [open, setOpen] = useState<string | null>(null);
  const steps: EditRecord[] = history.data ?? [];
  if (steps.length === 0 && !undo.isError) return null;
  return (
    <details className="edit-history" open={steps.some((s) => !s.undone)}>
      <summary>History of changes ({steps.length})</summary>
      <ul>
        {steps.map((s) => (
          <li key={s.id} className={s.undone ? "undone" : undefined}>
            <div className="edit-history-head">
              <span className="doc-meta">
                {new Date(s.createdAt).toLocaleString([], {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </span>
              <strong>“{s.prompt}”</strong>
              {s.undone && <span className="edit-state state-rejected">undone</span>}
            </div>
            <ul className="edit-history-changes">
              {s.accepted.map((a, i) => (
                <li key={i}>
                  {a.title}
                  {a.change ? `: ${a.change}` : ""}
                </li>
              ))}
            </ul>
            <div className="edit-history-actions">
              <button
                type="button"
                className="text-button"
                onClick={() => setOpen(open === s.id ? null : s.id)}
              >
                {open === s.id
                  ? "Hide the sentences"
                  : `See the ${s.changes.length} changed sentences`}
              </button>
              {!s.undone && (
                <button
                  type="button"
                  className="button small"
                  disabled={undo.isPending}
                  onClick={() => {
                    if (
                      window.confirm(
                        "Go back to the document as it was before this step? Later steps are undone too.",
                      )
                    )
                      undo.mutate(s.id);
                  }}
                >
                  Go back to before this
                </button>
              )}
            </div>
            {open === s.id &&
              s.changes.map((c) => (
                <div key={c.index} className="edit-history-sentence">
                  <div className="edit-change-label">Sentence {c.index + 1}</div>
                  {c.before.text !== null && <div className="edit-before">{c.before.text}</div>}
                  <div className="edit-after">{c.after.text}</div>
                  <div className="edit-history-graphs">
                    {c.before.penman && (
                      <pre className="penman-block">
                        <PenmanView code={formatPenman(c.before.penman)} />
                      </pre>
                    )}
                    {c.after.penman && (
                      <pre className="penman-block">
                        <PenmanView code={formatPenman(c.after.penman)} />
                      </pre>
                    )}
                  </div>
                </div>
              ))}
          </li>
        ))}
      </ul>
      {undo.isError && <p className="error-text">{(undo.error as Error).message}</p>}
    </details>
  );
}
