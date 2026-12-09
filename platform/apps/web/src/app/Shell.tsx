import type { ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import type { Profile } from "@semproj/contracts";
import { useLogout } from "../lib/hooks";
import { EURECOM_URL, EurecomLogo } from "./SiteChrome";

// Signed-in frame: a full-width header (logo, product, account) above the
// navigation sidebar and the page content.
export function Shell({ user, children }: { user: Profile; children: ReactNode }) {
  const logout = useLogout();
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
          <span className="app-header-name">
            {user.displayName}
            <span className="app-header-email">{user.email}</span>
          </span>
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
            {user.permissions.includes("editor") && (
              <NavLink to="/editor" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Editor
              </NavLink>
            )}
            {user.permissions.includes("users.manage") && (
              <NavLink to="/people" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                People &amp; access
              </NavLink>
            )}
          </nav>
          <div className="sidebar-institution">
            <a href={EURECOM_URL} target="_blank" rel="noreferrer">EURECOM · Sophia Antipolis</a>
          </div>
        </aside>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
