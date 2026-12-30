import { useState, type ReactNode } from "react";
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
  const [navOpen, setNavOpen] = useState(() => {
    const saved = localStorage.getItem("nav-open");
    // The menu starts folded so the page gets the room; the header button pins it open, and on a
    // desktop it also slides out while the pointer is at the left edge.
    return saved === "1";
  });
  const [peek, setPeek] = useState(false);
  const toggleNav = () => {
    setNavOpen((open) => {
      localStorage.setItem("nav-open", open ? "0" : "1");
      return !open;
    });
  };
  return (
    <div className="app-frame">
      <header className="app-header">
        <div className="app-header-brand">
          <button
            className="menu-button"
            onClick={toggleNav}
            aria-expanded={navOpen}
            aria-controls="side-menu"
            aria-label={navOpen ? "Hide the menu" : "Show the menu"}
          >
            <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden>
              <path
                d="M3 5.5h14M3 10h14M3 14.5h14"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
            </svg>
          </button>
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

      <div className={navOpen ? "shell" : peek ? "shell nav-closed nav-peek" : "shell nav-closed"}>
        {!navOpen && <div className="nav-hotzone" aria-hidden onMouseEnter={() => setPeek(true)} />}
        <aside className="sidebar" id="side-menu" onMouseLeave={() => setPeek(false)}>
          <nav onClick={(e) => (e.target as HTMLElement).closest("a") && setPeek(false)}>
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
            {(user.permissions.includes("review") || user.permissions.includes("review.admin")) && (
              <NavLink
                to="/check"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                To check
              </NavLink>
            )}
            {(user.permissions.includes("review") || user.permissions.includes("review.admin")) && (
              <NavLink
                to="/review"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                Review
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
