import { useState } from "react";
import {
  REQUESTABLE_PERMISSIONS,
  type Permission,
  type RequestablePermission,
} from "@semproj/contracts";
import { useCreateAccessRequest, useMyAccessRequests } from "../lib/hooks";
import { PERMISSION_LABELS } from "./permission-labels";

const DESCRIPTIONS: Record<RequestablePermission, string> = {
  editor: "Write and parse documents in the editor.",
  "editor.debug": "See the decisions the editor made for each parse.",
  developer: "Browse the dataset and the annotation guidelines.",
  review:
    "Comment on dataset sentences: mark what is wrong and propose a fix. Nothing is changed in the dataset.",
};

// Ask an administrator for a permission. The answer appears here once it is decided.
export function AccessRequestPanel({ permissions }: { permissions: Permission[] }) {
  const mine = useMyAccessRequests();
  const create = useCreateAccessRequest();
  const [asking, setAsking] = useState<RequestablePermission | null>(null);
  const [reason, setReason] = useState("");
  const requests = mine.data ?? [];

  const submit = (permission: RequestablePermission) => {
    create.mutate(
      { permission, reason },
      {
        onSuccess: () => {
          setAsking(null);
          setReason("");
        },
      },
    );
  };

  return (
    <div className="access-panel">
      <ul className="access-options">
        {REQUESTABLE_PERMISSIONS.map((p) => {
          const owned = permissions.includes(p);
          const pending = requests.find((r) => r.permission === p && r.status === "pending");
          const last = requests.find((r) => r.permission === p); // newest first
          return (
            <li key={p} className="access-option">
              <div className="access-text">
                <strong>{PERMISSION_LABELS[p]}</strong>
                <span className="note">{DESCRIPTIONS[p]}</span>
              </div>
              <div className="access-state">
                {owned ? (
                  <span className="access-granted">Granted</span>
                ) : pending ? (
                  <span className="note">
                    Requested on {new Date(pending.createdAt).toLocaleDateString()}, waiting
                  </span>
                ) : asking === p ? (
                  <form
                    className="request-form"
                    onSubmit={(e) => {
                      e.preventDefault();
                      submit(p);
                    }}
                  >
                    <label>
                      Why you need it (optional)
                      <textarea
                        value={reason}
                        maxLength={500}
                        rows={2}
                        onChange={(e) => setReason(e.target.value)}
                      />
                    </label>
                    <div className="request-actions">
                      <button
                        className="button small primary"
                        type="submit"
                        disabled={create.isPending}
                      >
                        Send request
                      </button>
                      <button
                        className="button small"
                        type="button"
                        onClick={() => setAsking(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                ) : (
                  <button
                    className="button small"
                    onClick={() => {
                      create.reset();
                      setAsking(p);
                    }}
                  >
                    Ask for access
                  </button>
                )}
                {!owned && !pending && last?.status === "denied" && (
                  <span className="access-denied">
                    Denied{last.decisionNote ? `: ${last.decisionNote}` : ""}
                  </span>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {create.isError && <p className="error-text">{(create.error as Error).message}</p>}
    </div>
  );
}
