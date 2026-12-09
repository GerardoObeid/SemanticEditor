import { useLogout } from "../lib/hooks";
import type { Profile } from "@semproj/contracts";
import { SiteFooter, SiteHeader } from "./SiteChrome";
import { AccessRequestPanel } from "./AccessRequestPanel";

// A signed-in identity without the editor permission: the account is not set up.
export function NoAccessPage({ user }: { user: Profile }) {
  const logout = useLogout();
  return (
    <div className="public-page">
      <SiteHeader showSignIn={false} />
      <main className="public-main">
        <section className="access-card">
          <span className="access-badge" aria-hidden>
            <svg
              viewBox="0 0 24 24"
              width="22"
              height="22"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <rect x="4" y="11" width="16" height="10" rx="2" />
              <path d="M8 11V7a4 4 0 0 1 8 0v4" />
            </svg>
          </span>
          <h1>Account not set up</h1>
          <p className="access-sub">
            You are signed in as <strong>{user.email}</strong>, but no capability has been
            provisioned for this account yet. Ask an administrator for the editor permission below.
          </p>
          <div className="section-head access-head">
            <h2>Ask for access</h2>
          </div>
          <AccessRequestPanel permissions={user.permissions} />
          <button
            className="button primary"
            onClick={() => logout.mutate()}
            disabled={logout.isPending}
          >
            Sign out
          </button>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
