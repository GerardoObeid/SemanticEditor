import type { ReactNode } from "react";
import { endpoints } from "@semproj/contracts";

// Shared header and footer for the public pages (landing, account not set up).
// The EURECOM logo is a white-background PNG, so it sits on a white card.

export const EURECOM_URL = "https://www.eurecom.fr";

export function EurecomLogo({ className = "" }: { className?: string }) {
  return (
    <img
      className={`eurecom-logo ${className}`}
      src="/eurecom-logo.png"
      alt="EURECOM – Sophia Antipolis"
    />
  );
}

export function SiteHeader({ showSignIn = true }: { showSignIn?: boolean }) {
  return (
    <header className="site-header">
      <div className="site-header-inner">
        <div className="site-brand">
          <span className="site-logo-card">
            <EurecomLogo />
          </span>
          <span className="site-brand-text">
            <span className="site-brand-name">Semantic Graph Editor</span>
            <span className="site-brand-sub">
              SEMESTER PROJECT · EDITING MEANING NOT JUST TEXT
            </span>
          </span>
        </div>
        {showSignIn && (
          <a className="button site-signin" href={endpoints.signIn}>
            Sign in
          </a>
        )}
      </div>
    </header>
  );
}

export function SiteFooter({ note }: { note?: ReactNode }) {
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <div className="site-footer-brand">
          <span className="site-logo-card site-logo-card-small">
            <EurecomLogo />
          </span>
          <span className="site-footer-text">
            <span className="site-footer-name">Semantic Graph Editor</span>
            <span className="site-footer-muted">
              EURECOM, Sophia Antipolis ·{" "}
              <a href={EURECOM_URL} target="_blank" rel="noreferrer">
                eurecom.fr
              </a>
            </span>
          </span>
        </div>
        <div className="site-footer-credit">
          <span className="site-footer-credit-label">Project by</span>
          <span className="site-footer-credit-line">
            <strong>Gerardo Obeid Guzmán</strong> - Semester Project MSc Data
            Science
          </span>
        </div>
        {note && <p className="site-footer-note">{note}</p>}
      </div>
    </footer>
  );
}
