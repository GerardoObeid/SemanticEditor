import { Link } from "react-router-dom";
import type { DocumentSummary } from "@semproj/contracts";
import { useDocuments, useProfile } from "../lib/hooks";
import { AccessRequestPanel } from "./AccessRequestPanel";
import { LandingDemoGraph, PenmanView } from "./LandingDemoGraph";
import { REFERENCES, TIMELINE, USES, type Use } from "./home-content";
import { Section } from "./Section";

const EXAMPLE = `(s1e / exist-91
    :ARG2 (s1c / caterpillar
        :mod (s1b / big)
        :mod (s1g / green))
    :temporal (s1t / time
        :mod (s1p / past))
    :aspect state
    :modal-strength full-affirmative)`;

// Citation marks: [1], [6, 7]. Each one jumps to its entry in the reference list.
function Cite({ refs }: { refs: number[] }) {
  if (refs.length === 0) return null;
  return (
    <span className="cite">
      {refs.map((n, i) => (
        <span key={n}>
          {i > 0 && ", "}
          <a href={`#ref-${n}`} aria-label={`Reference ${n}`}>
            [{n}]
          </a>
        </span>
      ))}
    </span>
  );
}

const STEPS = [
  {
    title: "Parse",
    text: "Each sentence becomes a graph of concepts and roles, with PropBank rolesets.",
  },
  { title: "Align", text: "Every node is tied to the words it comes from." },
  {
    title: "Link",
    text: "Time, modality and coreference connect the sentences into one document graph.",
  },
  {
    title: "Edit",
    text: "A small language model changes the graph, and the text follows only what changed.",
  },
];

// Signed-in home: the project in one paragraph, the account's name, access, then its own documents.
export function HomePage() {
  const profile = useProfile();
  const documents = useDocuments();
  const docs: DocumentSummary[] = documents.data ?? [];
  const recent = [...docs].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)).slice(0, 5);
  const sentenceTotal = docs.reduce((sum, d) => sum + d.sentenceCount, 0);
  const lastEdit = recent[0]?.updatedAt;

  return (
    <div className="home home-page">
      <header className="home-hero">
        <div className="home-hero-copy">
          <h1>Edit the meaning of a text, not only its words.</h1>
          <p className="home-intro">
            We turn each sentence into a graph of its meaning, link the sentences into one document
            graph, and let a small language model change that graph instead of rewriting the text.
            What the graph does not mention cannot change by accident.
          </p>
          <div className="home-actions">
            {profile.data?.permissions.includes("editor") && (
              <Link className="btn-primary" to="/editor">
                Open the editor
              </Link>
            )}
            {profile.data?.permissions.includes("developer") && (
              <Link className="btn-secondary" to="/dataset">
                Browse the dataset
              </Link>
            )}
          </div>
        </div>
        <figure className="home-hero-figure">
          <LandingDemoGraph />
          <figcaption>
            One sentence from our documents: “Once upon a time there was a big green caterpillar.”
            Each box is a concept or an entity, each arrow a role.
          </figcaption>
        </figure>
      </header>

      <section className="home-mission" aria-labelledby="mission-title">
        <h2 id="mission-title" className="sr-only">
          Mission
        </h2>
        <blockquote>
          Make a change to a text a change to its meaning: small enough to read, specific enough to
          check, and easy to undo.
        </blockquote>
      </section>

      <section className="home-steps" aria-label="How it works">
        <ol>
          {STEPS.map((step, i) => (
            <li key={step.title}>
              <span className="home-step-num" aria-hidden>
                {i + 1}
              </span>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <Section id="why" title="Why meaning, and why UMR" note="Uniform Meaning Representation [6]">
        <div className="home-why">
          <div className="home-prose">
            <p>
              A language model that rewrites a paragraph can change a date, drop a negation or
              reassign who did what, and nothing marks it. A graph of the meaning makes those things
              explicit nodes and roles. A change becomes a few visible edits that a person can
              accept or refuse, and the same graph can be checked by a program.
            </p>
            <p>
              Uniform Meaning Representation extends Abstract Meaning Representation [2] in two ways
              [6]. It is designed to work across languages, including morphologically complex,
              low-resource ones. And it adds a document level, with aspect, modality, time and
              coreference between sentences. Our graphs use PropBank rolesets for concepts and roles
              [1] and are written in PENMAN notation.
            </p>
            <p>
              Whether editing through the graph really limits drift, compared with rewriting the
              text, is the question this project still has to measure.
            </p>
          </div>
          <figure className="home-code">
            <pre className="penman-block">
              <PenmanView code={EXAMPLE} />
            </pre>
            <figcaption>The same sentence in PENMAN, with its aspect and modality.</figcaption>
          </figure>
        </div>
      </Section>

      <Section
        id="uses"
        title="What it is for"
        note="Built, planned, and ideas nobody has tested yet."
      >
        <ul className="home-uses">
          {USES.map((use) => (
            <UseRow key={use.title} use={use} />
          ))}
        </ul>
      </Section>

      <Section
        id="timeline"
        title="Related work"
        note="From the role inventory we use to the first shared task on UMR parsing."
      >
        <ol className="home-timeline">
          {TIMELINE.map((item) => (
            <li key={`${item.year}-${item.title}`} className={item.ours ? "ours" : undefined}>
              <span className="home-year">{item.year}</span>
              <div>
                <h3>
                  {item.title} <Cite refs={item.refs} />
                </h3>
                <p>{item.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </Section>

      <Section
        id="references"
        title="References"
        note="Details checked against the ACL Anthology, publishers and arXiv on 2026-12-15."
      >
        <ol className="home-refs">
          {REFERENCES.map((r) => (
            <li key={r.n} id={`ref-${r.n}`} value={r.n}>
              {r.cite} <em>{r.venue}.</em>{" "}
              <a href={r.url} target="_blank" rel="noreferrer">
                Link
              </a>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="researcher" title="Researcher" note="EURECOM, Sophia Antipolis">
        <p className="home-researcher">
          <strong>Gerardo Obeid</strong>, researcher at EURECOM. This platform and the dataset
          behind it are the semester project “Editing Meaning, Not Just Text”.
        </p>
      </Section>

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

      {profile.data && (
        <Section id="access" title="Access" note="An administrator answers each request.">
          <AccessRequestPanel permissions={profile.data.permissions} />
        </Section>
      )}
    </div>
  );
}

function UseRow({ use }: { use: Use }) {
  return (
    <li className="home-use">
      <span className={`use-status use-${use.status.toLowerCase()}`}>{use.status}</span>
      <div>
        <h3>
          {use.title} <Cite refs={use.refs} />
        </h3>
        <p>{use.text}</p>
      </div>
    </li>
  );
}
