import type { ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import type { Profile } from "@semproj/contracts";
import { useAccessRequests, useLogout } from "../lib/hooks";
import { EURECOM_URL, EurecomLogo } from "./SiteChrome";
import { NameEditor } from "./NameEditor";

// Signed-in frame: a full-width header (logo, product, account) above the
// navigation sidebar and the page content.
export function Shell({ user, children }: { user: Profile; children: ReactNode }) {
  const logout = useLogout();
  const isAdmin = user.permissions.includes("users.manage");
  const requests = useAccessRequests(isAdmin);
  const waiting = (requests.data ?? []).filter((r) => r.status === "pending").length;
  const navigate = useNavigate();
  return (
    <div className="app-frame">
      <header className="app-header">
        <div className="app-header-brand">
          <EurecomLogo className="app-header-logo" />
          <span className="app-header-divider" aria-hidden />
          <span className="app-header-title">Semantic Graph Editor</span>
        </div>
        <div className="app-header-user">
          <NameEditor name={user.displayName} email={user.email} />
          <button
            className="button small"
            onClick={() => {
              logout.mutate(undefined, { onSuccess: () => navigate("/") });
            }}
            disabled={logout.isPending}
          >
            Sign out
          </button>
        </div>
      </header>

      <div className="shell">
        <aside className="sidebar">
          <nav>
            <NavLink
              to="/"
              end
              className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
            >
              Home
            </NavLink>
            {user.permissions.includes("editor") && (
              <NavLink
                to="/editor"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                Editor
              </NavLink>
            )}
            {user.permissions.includes("developer") && (
              <NavLink
                to="/dataset"
                end
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                Dataset
              </NavLink>
            )}
            {user.permissions.includes("developer") && (
              <NavLink
                to="/dataset/guidelines"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                Guidelines
              </NavLink>
            )}
            {isAdmin && (
              <NavLink
                to="/people"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                People &amp; access
                {waiting > 0 && (
                  <span className="nav-badge" aria-label={`${waiting} requests waiting`}>
                    {waiting}
                  </span>
                )}
              </NavLink>
            )}
          </nav>
          <div className="sidebar-institution">
            <a href={EURECOM_URL} target="_blank" rel="noreferrer">
              EURECOM, Sophia Antipolis
            </a>
          </div>
        </aside>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
