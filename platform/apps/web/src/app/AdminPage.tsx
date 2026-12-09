import { useState } from "react";
import { type AccessRequest, type Permission } from "@semproj/contracts";
import { useAccessRequests, useDecideAccessRequest } from "../lib/hooks";
import { PERMISSION_LABELS } from "./permission-labels";
import { Section } from "./Section";

// People & access: the requests that accounts send. Nothing else is managed here;
// permissions are granted by approving a request or with the operator command.
export function AdminPage() {
  const requests = useAccessRequests(true);
  const list = requests.data ?? [];
  const pending = list.filter((r) => r.status === "pending");
  const decided = list.filter((r) => r.status !== "pending").slice(0, 20);

  return (
    <div className="admin">
      <header className="page-head">
        <h1>People &amp; access</h1>
        <p className="lede">
          Accounts ask for a permission here. Approve a request to grant it, or deny it with a short
          note.
        </p>
      </header>

      <Section
        id="waiting"
        title="Waiting for a decision"
        note={
          pending.length
            ? `${pending.length} ${pending.length === 1 ? "request" : "requests"}`
            : undefined
        }
      >
        {requests.isLoading && <p className="note">Loading requests…</p>}
        {requests.isError && <p className="error-text">Could not load the requests.</p>}
        {!requests.isLoading && pending.length === 0 && <p className="note">Nothing is waiting.</p>}
        {pending.length > 0 && <PendingTable rows={pending} />}
      </Section>

      <Section id="decided" title="Recent decisions" note="The last twenty answers, newest first.">
        {decided.length === 0 ? (
          <p className="note">No decision has been made yet.</p>
        ) : (
          <DecidedTable rows={decided} />
        )}
      </Section>
    </div>
  );
}

function PendingTable({ rows }: { rows: AccessRequest[] }) {
  const decide = useDecideAccessRequest();
  const [notes, setNotes] = useState<Record<string, string>>({});

  const answer = (r: AccessRequest, decision: "approve" | "deny") =>
    decide.mutate({ id: r.id, input: { decision, note: notes[r.id] || undefined } });

  return (
    <>
      <table className="admin-table">
        <thead>
          <tr>
            <th scope="col">Person</th>
            <th scope="col">Asks for</th>
            <th scope="col">Reason</th>
            <th scope="col">Asked</th>
            <th scope="col">Answer</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <strong>{r.displayName}</strong>
                <div className="note">{r.email}</div>
              </td>
              <td>{PERMISSION_LABELS[r.permission as Permission] ?? r.permission}</td>
              <td className="reason">
                {r.reason || <span className="note">No reason given</span>}
              </td>
              <td className="nowrap">
                {new Date(r.createdAt).toLocaleDateString(undefined, { dateStyle: "medium" })}
              </td>
              <td className="answer">
                <input
                  className="input"
                  aria-label={`Note for ${r.displayName}`}
                  placeholder="Note (optional)"
                  value={notes[r.id] ?? ""}
                  maxLength={500}
                  onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })}
                />
                <div className="request-actions">
                  <button
                    className="button small primary"
                    onClick={() => answer(r, "approve")}
                    disabled={decide.isPending}
                  >
                    Approve
                  </button>
                  <button
                    className="button small"
                    onClick={() => answer(r, "deny")}
                    disabled={decide.isPending}
                  >
                    Deny
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {decide.isError && <p className="error-text">{(decide.error as Error).message}</p>}
    </>
  );
}

function DecidedTable({ rows }: { rows: AccessRequest[] }) {
  return (
    <table className="admin-table">
      <thead>
        <tr>
          <th scope="col">Person</th>
          <th scope="col">Permission</th>
          <th scope="col">Answer</th>
          <th scope="col">Note</th>
          <th scope="col">Decided</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.id}>
            <td>{r.displayName}</td>
            <td>{PERMISSION_LABELS[r.permission as Permission] ?? r.permission}</td>
            <td className={r.status === "approved" ? "status-approved" : "status-denied"}>
              {r.status === "approved" ? "Approved" : "Denied"}
            </td>
            <td>{r.decisionNote || <span className="note">—</span>}</td>
            <td className="nowrap">
              {r.decidedAt
                ? new Date(r.decidedAt).toLocaleDateString(undefined, { dateStyle: "medium" })
                : "—"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
