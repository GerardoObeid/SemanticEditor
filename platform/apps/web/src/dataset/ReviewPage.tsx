import { useState } from "react";
import { Link } from "react-router-dom";
import { REVIEW_ERROR_KINDS, type ReviewComment } from "@semproj/contracts";
import {
  useAllReviewComments,
  useDecideReviewComment,
  useDeleteReviewComment,
  useExportReviewComments,
  useMyReviewComments,
  useProfile,
} from "../lib/hooks";

const KIND_LABEL = new Map<string, string>(REVIEW_ERROR_KINDS.map((k) => [k.kind, k.label]));

// Review comments. A reviewer sees their own; the administrator (review.admin) also sees everyone's,
// accepts or rejects them, and exports the accepted ones as a batch for the dataset side.
export function ReviewPage() {
  const profile = useProfile();
  const isAdmin = Boolean(profile.data?.permissions.includes("review.admin"));
  const canReview = Boolean(profile.data?.permissions.includes("review"));
  const [tab, setTab] = useState<"mine" | "all">(isAdmin ? "all" : "mine");
  const [status, setStatus] = useState("open");

  return (
    <div className="review-page">
      <h1>Review comments</h1>
      <p className="lede">
        Comments on dataset sentences. They are kept in the platform and never change the dataset:
        an administrator accepts or rejects each one, then exports the accepted ones for the dataset
        team.
      </p>
      <div className="set-switch" role="tablist" aria-label="Which comments">
        {canReview && (
          <button
            role="tab"
            aria-selected={tab === "mine"}
            className={tab === "mine" ? "view-tab active" : "view-tab"}
            onClick={() => setTab("mine")}
          >
            My comments
          </button>
        )}
        {isAdmin && (
          <button
            role="tab"
            aria-selected={tab === "all"}
            className={tab === "all" ? "view-tab active" : "view-tab"}
            onClick={() => setTab("all")}
          >
            All comments
          </button>
        )}
      </div>
      {tab === "mine" && canReview && <MineList />}
      {tab === "all" && isAdmin && <AdminList status={status} setStatus={setStatus} />}
    </div>
  );
}

function MineList() {
  const mine = useMyReviewComments();
  const remove = useDeleteReviewComment();
  if (mine.isLoading) return <p className="note">Loading…</p>;
  if (mine.isError) return <p className="error-text">{(mine.error as Error).message}</p>;
  const rows = mine.data ?? [];
  if (rows.length === 0)
    return (
      <p className="note">
        You have not commented yet. Open a sentence in the <Link to="/dataset">Dataset</Link> and
        use “Add a comment”.
      </p>
    );
  return (
    <ul className="review-cards">
      {rows.map((c) => (
        <Card key={c.id} c={c}>
          {c.status === "open" && (
            <button
              type="button"
              className="button small"
              onClick={() => remove.mutate(c.id)}
              disabled={remove.isPending}
            >
              Delete
            </button>
          )}
        </Card>
      ))}
    </ul>
  );
}

function AdminList({ status, setStatus }: { status: string; setStatus: (s: string) => void }) {
  const all = useAllReviewComments(status, true);
  const decide = useDecideReviewComment();
  const exporter = useExportReviewComments();
  const [notes, setNotes] = useState<Record<string, string>>({});
  const rows = all.data ?? [];

  const download = (name: string, content: string) => {
    const url = URL.createObjectURL(new Blob([content], { type: "application/x-ndjson" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}.jsonl`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      <div className="review-toolbar">
        <label>
          Show{" "}
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="open">open</option>
            <option value="accepted">accepted</option>
            <option value="rejected">rejected</option>
            <option value="">all</option>
          </select>
        </label>
        <button
          type="button"
          className="button small"
          onClick={() => exporter.mutate()}
          disabled={exporter.isPending}
        >
          Export accepted comments
        </button>
      </div>
      {exporter.isError && <p className="error-text">{(exporter.error as Error).message}</p>}
      {exporter.data && (
        <p className="note" role="status">
          {exporter.data.count === 0
            ? "Nothing new to export: no accepted comment is waiting."
            : `Batch ${exporter.data.batch}: ${exporter.data.count} comments.`}{" "}
          {exporter.data.file && <>Written to {exporter.data.file}. </>}
          {exporter.data.count > 0 && (
            <button
              type="button"
              className="text-button"
              onClick={() => download(exporter.data!.batch, exporter.data!.content)}
            >
              Download the file
            </button>
          )}
        </p>
      )}
      {all.isLoading && <p className="note">Loading…</p>}
      {all.isError && <p className="error-text">{(all.error as Error).message}</p>}
      {all.data && rows.length === 0 && <p className="note">No comments with this status.</p>}
      <ul className="review-cards">
        {rows.map((c) => (
          <Card key={c.id} c={c} showUser>
            {c.status === "open" && (
              <div className="review-decide">
                <input
                  placeholder="Note for the author (optional)"
                  aria-label="Note for the author"
                  value={notes[c.id] ?? ""}
                  maxLength={500}
                  onChange={(e) => setNotes((n) => ({ ...n, [c.id]: e.target.value }))}
                />
                <button
                  type="button"
                  className="button primary small"
                  disabled={decide.isPending}
                  onClick={() =>
                    decide.mutate({ id: c.id, input: { decision: "accept", note: notes[c.id] } })
                  }
                >
                  Accept
                </button>
                <button
                  type="button"
                  className="button small"
                  disabled={decide.isPending}
                  onClick={() =>
                    decide.mutate({ id: c.id, input: { decision: "reject", note: notes[c.id] } })
                  }
                >
                  Reject
                </button>
              </div>
            )}
          </Card>
        ))}
      </ul>
    </>
  );
}

function Card({
  c,
  showUser,
  children,
}: {
  c: ReviewComment;
  showUser?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <li className="review-card">
      <header>
        <Link to={`/dataset/${c.docId}`}>{c.sentenceId}</Link>
        <span className={`review-status status-${c.status}`}>{c.status}</span>
        <span className="note">
          {c.datasetVersion}
          {c.set === "model_output" ? " · model output, not reviewed" : ""}
          {showUser ? ` · ${c.user.displayName} (${c.user.email})` : ""}
          {" · "}
          {new Date(c.createdAt).toLocaleString()}
        </span>
      </header>
      <p className="review-sentence">{c.sentenceText}</p>
      {c.errors.length > 0 && (
        <ul className="review-errors">
          {c.errors.map((e, i) => (
            <li key={i}>
              <strong>{KIND_LABEL.get(e.kind) ?? e.kind}</strong> ({e.severity}
              {e.rule ? `, ${e.rule}` : ""})
              {e.target?.var ? ` at ${e.target.var} ${e.target.concept ?? ""}` : ""}
              {e.suggestedFrame ? `, suggested frame ${e.suggestedFrame}` : ""}
              {e.what ? `: ${e.what}` : ""}
            </li>
          ))}
        </ul>
      )}
      {c.comment && <p>{c.comment}</p>}
      {c.proposedGraph && (
        <details>
          <summary>Proposed graph</summary>
          <pre className="review-penman-view">{c.proposedGraph}</pre>
        </details>
      )}
      {c.admin && (
        <p className="note">
          Decided{c.admin.email ? ` by ${c.admin.email}` : ""}
          {c.admin.note ? `: ${c.admin.note}` : ""}
          {c.exportedBatch ? ` · exported in batch ${c.exportedBatch}` : ""}
        </p>
      )}
      {children}
    </li>
  );
}
