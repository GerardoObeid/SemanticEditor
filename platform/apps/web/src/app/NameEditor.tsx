import { useEffect, useRef, useState } from "react";
import { useUpdateMyName } from "../lib/hooks";

// The account's name in the header: the name, a pencil beside it, and the sign-in email below.
// The pencil opens a modal dialog; a saved name closes it and the header shows the new name.
export function NameEditor({ name, email }: { name: string; email: string }) {
  const [editing, setEditing] = useState(false);
  return (
    <>
      <span className="app-header-name">
        <span className="app-header-name-row">
          <span className="app-header-name-text">{name}</span>
          <button
            type="button"
            className="icon-button"
            aria-label="Edit your name"
            title="Edit your name"
            onClick={() => setEditing(true)}
          >
            <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true" focusable="false">
              <path d="M4 20h4L19 9l-4-4L4 16v4z" />
              <path d="M13.5 6.5l4 4" />
            </svg>
          </button>
        </span>
        <span className="app-header-email">{email}</span>
      </span>
      {editing && <NameDialog current={name} email={email} onDone={() => setEditing(false)} />}
    </>
  );
}

// The name as text, with a pencil that opens the editor in a dialog.
function NameRow({ name, email }: { name: string; email: string }) {
  const [editing, setEditing] = useState(false);
  return (
    <div className="name-row">
      <span className="name-value">{name}</span>
      <button
        type="button"
        className="icon-button"
        aria-label="Edit your name"
        title="Edit your name"
        onClick={() => setEditing(true)}
      >
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false">
          <path d="M4 20h4L19 9l-4-4L4 16v4z" />
          <path d="M13.5 6.5l4 4" />
        </svg>
      </button>
      {editing && <NameDialog current={name} email={email} onDone={() => setEditing(false)} />}
    </div>
  );
}

// A native modal dialog: Escape and Cancel close it; a saved name closes it too.
function NameDialog({
  current,
  email,
  onDone,
}: {
  current: string;
  email: string;
  onDone: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const update = useUpdateMyName();
  const [name, setName] = useState(current);
  const trimmed = name.trim();
  const changed = trimmed !== current;

  useEffect(() => {
    ref.current?.showModal();
  }, []);

  const close = () => ref.current?.close();

  return (
    <dialog ref={ref} className="name-dialog" aria-labelledby="name-dialog-title" onClose={onDone}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!changed || !trimmed) return;
          update.mutate({ displayName: trimmed }, { onSuccess: close });
        }}
      >
        <h3 id="name-dialog-title">Edit your name</h3>
        <label>
          Display name
          <input
            className="input"
            value={name}
            maxLength={80}
            autoFocus
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <p className="note">Your sign-in email is {email}. It cannot be changed here.</p>
        {update.isError && <p className="error-text">{(update.error as Error).message}</p>}
        <div className="name-actions">
          <button
            className="button small primary"
            type="submit"
            disabled={!changed || update.isPending}
          >
            Save
          </button>
          <button className="button small" type="button" onClick={close}>
            Cancel
          </button>
        </div>
      </form>
    </dialog>
  );
}
