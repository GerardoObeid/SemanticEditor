import type { ReactNode } from "react";
import { endpoints } from "@semproj/contracts";

// Shared header and footer for the public pages (landing, account not set up).
// The EURECOM logo is a white-background PNG: it sits directly on the white
// header band, with a hairline rule, and is never recoloured.

export const EURECOM_URL = "https://www.eurecom.fr";

export function EurecomLogo({ className = "" }: { className?: string }) {
  return (
    <img
      className={`eurecom-logo ${className}`}
      src="/eurecom-logo.png"
      alt="EURECOM, Sophia Antipolis"
    />
  );
}

export function SiteHeader({ showSignIn = true }: { showSignIn?: boolean }) {
  return (
    <header className="site-header">
      <div className="site-header-inner">
        <div className="site-brand">
          <EurecomLogo />
          <span className="site-brand-text">
            <span className="site-brand-name">Semantic Graph Editor</span>
            <span className="site-brand-sub">Semester project</span>
          </span>
        </div>
        {showSignIn && (
          <a className="site-signin" href={endpoints.signIn}>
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
        <EurecomLogo className="site-footer-logo" />
        <div className="site-footer-text">
          <span className="site-footer-name">Semantic Graph Editor</span>
          <span>EURECOM, Sophia Antipolis</span>
          <a href={EURECOM_URL} target="_blank" rel="noreferrer">
            eurecom.fr
          </a>
          <span>Project by Gerardo Obeid Guzmán, semester project, MSc Data Science</span>
        </div>
        {note && <p className="site-footer-note">{note}</p>}
      </div>
    </footer>
  );
}
