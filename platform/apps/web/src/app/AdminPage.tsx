import { useState } from "react";
import { PERMISSIONS, type Permission, type UserAdmin } from "@semproj/contracts";
import { useCreateUser, useUpdateUser, useUsers } from "../lib/hooks";
import { ApiError } from "../lib/api";

const PERMISSION_LABELS: Record<Permission, string> = {
  editor: "Editor",
  "editor.debug": "Debug mode",
  "users.manage": "People & access",
};

export function AdminPage({ currentUserId }: { currentUserId: string }) {
  const users = useUsers();
  if (users.isLoading) return <div className="page-loading">Loading…</div>;
  if (users.isError) return <div className="page-error">Could not load users.</div>;

  return (
    <div className="admin">
      <h1>People &amp; access</h1>
      <p className="page-sub">
        Every registered account can use the editor and create documents. Use this page to change
        what a person can do; per-person quotas can be added later.
      </p>
      <CreateUserForm />
      <table className="admin-table">
        <thead>
          <tr>
            <th>Person</th>
            <th>Permissions</th>
            <th>Created</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {(users.data ?? []).map((user) => (
            <UserRow key={user.id} user={user} currentUserId={currentUserId} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CreateUserForm() {
  const create = useCreateUser();
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<string | null>(null);

  const submit = () => {
    setError(null);
    setCreated(null);
    create.mutate(
      { email, displayName, permissions },
      {
        onSuccess: (user) => {
          setCreated(`${user.email} can now sign in.`);
          setEmail("");
          setDisplayName("");
          setPermissions([]);
        },
        onError: (err) => setError(err instanceof ApiError ? err.message : "Could not create the account"),
      },
    );
  };

  return (
    <section className="admin-create">
      <h2>Create account</h2>
      <div className="admin-create-row">
        <input
          className="input"
          placeholder="email@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <input
          className="input"
          placeholder="Display name"
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
        />
      </div>
      <div className="admin-perms-row">
        {PERMISSIONS.map((permission) => (
          <label key={permission} className="check">
            <input
              type="checkbox"
              checked={permissions.includes(permission)}
              onChange={(e) =>
                setPermissions((prev) =>
                  e.target.checked ? [...prev, permission] : prev.filter((p) => p !== permission),
                )
              }
            />
            {PERMISSION_LABELS[permission]}
          </label>
        ))}
      </div>
      <button className="button primary" onClick={submit} disabled={create.isPending || !email || !displayName}>
        Create account
      </button>
      {created && <p className="ok-text">{created}</p>}
      {error && <p className="error-text">{error}</p>}
    </section>
  );
}

function UserRow({ user, currentUserId }: { user: UserAdmin; currentUserId: string }) {
  const update = useUpdateUser();
  const [error, setError] = useState<string | null>(null);
  const isSelf = user.id === currentUserId;

  const patch = (input: Parameters<typeof update.mutate>[0]["input"]) => {
    setError(null);
    update.mutate({ id: user.id, input }, { onError: (err) => setError(err instanceof ApiError ? err.message : "Change failed") });
  };

  const togglePermission = (permission: Permission) => {
    const has = user.permissions.includes(permission);
    patch({ permissions: has ? user.permissions.filter((p) => p !== permission) : [...user.permissions, permission] });
  };

  return (
    <tr className={user.isDisabled ? "admin-row-disabled" : undefined}>
      <td>
        <div className="admin-name">
          {user.displayName}
          {isSelf && <span className="admin-self">you</span>}
        </div>
        <div className="admin-email">{user.email}</div>
      </td>
      <td>
        <div className="admin-perms-row">
          {PERMISSIONS.map((permission) => (
            <label key={permission} className="check">
              <input
                type="checkbox"
                checked={user.permissions.includes(permission)}
                disabled={update.isPending}
                onChange={() => togglePermission(permission)}
              />
              {PERMISSION_LABELS[permission]}
            </label>
          ))}
        </div>
      </td>
      <td className="admin-date">{new Date(user.createdAt).toLocaleDateString()}</td>
      <td>
        {isSelf ? (
          <span className="admin-self-note">—</span>
        ) : (
          <button
            className="button small"
            disabled={update.isPending}
            onClick={() => patch({ isDisabled: !user.isDisabled })}
          >
            {user.isDisabled ? "Enable" : "Disable"}
          </button>
        )}
        {error && <div className="error-text">{error}</div>}
      </td>
    </tr>
  );
}
