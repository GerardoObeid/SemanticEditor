import { Navigate, Route, Routes } from "react-router-dom";
import { useEffect } from "react";
import { useProfile } from "../lib/hooks";
import { setCsrfToken } from "../lib/api";
import { LandingPage } from "./LandingPage";
import { NoAccessPage } from "./NoAccessPage";
import { Shell } from "./Shell";
import { EditorPage } from "../editor/EditorPage";
import { AdminPage } from "./AdminPage";

export function App() {
  const profile = useProfile();

  useEffect(() => {
    if (profile.data) setCsrfToken(profile.data.csrfToken);
    if (profile.data === null) setCsrfToken(null);
  }, [profile.data]);

  if (profile.isLoading) return <div className="page-loading">Loading…</div>;
  if (profile.isError) return <div className="page-error">The API is not reachable. Is it running on port 4317?</div>;

  const user = profile.data ?? null;

  // Unauthenticated: the public landing page explains the project first.
  if (!user) {
    return (
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    );
  }

  // Affordances come from effective permissions; the API stays authoritative.
  const canEditor = user.permissions.includes("editor");
  const canPeople = user.permissions.includes("users.manage");
  if (!canEditor && !canPeople) return <NoAccessPage user={user} />;

  return (
    <Shell user={user}>
      <Routes>
        {canEditor && <Route path="/" element={<Navigate to="/editor" replace />} />}
        {canEditor && <Route path="/editor" element={<EditorPage />} />}
        {canEditor && <Route path="/editor/:documentId" element={<EditorPage />} />}
        {canPeople && <Route path="/people" element={<AdminPage currentUserId={user.id} />} />}
        <Route path="*" element={<Navigate to={canEditor ? "/editor" : "/people"} replace />} />
      </Routes>
    </Shell>
  );
}
