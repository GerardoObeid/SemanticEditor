import { Link } from "react-router-dom";
import type { DocumentSummary } from "@semproj/contracts";
import { useDocuments, useProfile } from "../lib/hooks";
import { AccessRequestPanel } from "./AccessRequestPanel";
import { Section } from "./Section";

// Signed-in home: the project in one paragraph, the account's name, access, then its own documents.
export function HomePage() {
  const profile = useProfile();
  const documents = useDocuments();
  const docs: DocumentSummary[] = documents.data ?? [];
  const recent = [...docs].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)).slice(0, 5);
  const sentenceTotal = docs.reduce((sum, d) => sum + d.sentenceCount, 0);
  const lastEdit = recent[0]?.updatedAt;

  return (
    <div className="home">
      <p className="lede">
        This is a semester project at EURECOM. The goal is a small language model that edits a
        document by editing a graph of its meaning, so a rewrite cannot change more than was asked.
      </p>

      {profile.data && (
        <Section id="access" title="Access" note="An administrator answers each request.">
          <AccessRequestPanel permissions={profile.data.permissions} />
        </Section>
      )}

      <Section id="work" title="Your documents" note="The five most recently edited.">
        <div className="stat-row">
          <div className="stat">
            <span className="stat-num">{docs.length}</span>
            <span className="stat-label">documents</span>
          </div>
          <div className="stat">
            <span className="stat-num">{sentenceTotal}</span>
            <span className="stat-label">sentences across them</span>
          </div>
          <div className="stat">
            <span className="stat-num date-text">
              {lastEdit
                ? new Date(lastEdit).toLocaleDateString(undefined, { dateStyle: "medium" })
                : "–"}
            </span>
            <span className="stat-label">last edit</span>
          </div>
        </div>
        {recent.length === 0 ? (
          <p className="note">
            No documents yet. Open the editor and write or paste a text to start.
          </p>
        ) : (
          <table className="doc-table">
            <thead>
              <tr>
                <th scope="col">Title</th>
                <th scope="col">Sentences</th>
                <th scope="col">Updated</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((d) => (
                <tr key={d.id}>
                  <td>
                    <Link to={`/editor/${d.id}`}>{d.title || "Untitled"}</Link>
                  </td>
                  <td>{d.sentenceCount}</td>
                  <td>
                    {new Date(d.updatedAt).toLocaleString(undefined, {
                      dateStyle: "medium",
                      timeStyle: "short",
                    })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>
    </div>
  );
}
