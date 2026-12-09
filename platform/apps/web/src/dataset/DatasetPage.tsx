import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import type { DatasetDocument, DatasetDocumentSummary, DatasetSentence } from "@semproj/contracts";
import { useDatasetCatalog, useDatasetDocument } from "../lib/hooks";
import { DEFAULT_ZOOM, GraphView } from "../graph/GraphView";
import { PenmanView } from "../app/LandingDemoGraph";
import { Section } from "../app/Section";

// Dataset construction: our documents by stage, read-only for now. When a document
// is selected, the page always shows the same order: basic figures of the document,
// then the selected sentence with its sentence-level graph, its alignments and its
// document-level annotations. Annotation comes later.

const STAGE_TITLE: Record<"training" | "new", string> = {
  training: "Training set",
  new: "New documents",
};

export function DatasetPage() {
  const params = useParams<{ documentId?: string }>();
  const catalog = useDatasetCatalog();
  const [listOpen, setListOpen] = useState(true);
  const documents = catalog.data?.documents ?? [];
  const selectedId = params.documentId ?? documents[0]?.id ?? null;
  const doc = useDatasetDocument(selectedId);

  const byStage = useMemo(() => {
    const groups: Record<"training" | "new", DatasetDocumentSummary[]> = { training: [], new: [] };
    for (const d of documents) groups[d.stage].push(d);
    return groups;
  }, [documents]);

  if (catalog.isLoading) return <p className="page-loading">Loading the dataset…</p>;
  if (catalog.isError) {
    return (
      <div className="dataset">
        <h1>Dataset construction</h1>
        <p className="error-text">{(catalog.error as Error).message}</p>
      </div>
    );
  }

  return (
    <div className="dataset">
      <header className="dataset-head">
        <h1>Dataset construction</h1>
        <p className="lede">
          Our documents by stage. Read each sentence with its graph, its word alignment and the
          links between sentences. Nothing here is edited yet.
        </p>
      </header>

      <Section
        id="stages"
        title="Stages"
        note="Each stage is a set of documents with its own status."
      >
        <table className="modes-table">
          <thead>
            <tr>
              <th scope="col">Stage</th>
              <th scope="col">Documents</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {(catalog.data?.stages ?? []).map((s) => (
              <tr key={s.id}>
                <td data-label="Stage">
                  <strong>{s.label}</strong>
                </td>
                <td data-label="Documents">{s.documents}</td>
                <td data-label="Status">{s.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <div className={listOpen ? "dataset-body" : "dataset-body list-hidden"}>
        {listOpen && (
          <nav className="dataset-list" aria-label="Documents">
            <div className="dataset-list-bar">
              <span className="note">Documents</span>
              <button type="button" className="text-button" onClick={() => setListOpen(false)}>
                Hide
              </button>
            </div>
            {(["training", "new"] as const).map((stage) => (
              <div key={stage} className="dataset-group">
                <h3>{STAGE_TITLE[stage]}</h3>
                <ul>
                  {byStage[stage].map((d) => (
                    <li key={d.id}>
                      <Link
                        to={`/dataset/${d.id}`}
                        className={d.id === selectedId ? "doc-link active" : "doc-link"}
                        aria-current={d.id === selectedId ? "page" : undefined}
                      >
                        <span className="doc-link-id">{d.id}</span>
                        <span className="doc-link-meta">
                          {[d.split, d.domain, `${d.sentenceCount} sentences`]
                            .filter(Boolean)
                            .join(", ")}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        )}

        <main className="dataset-doc" aria-live="polite">
          {!listOpen && (
            <div className="dataset-list-bar">
              <button type="button" className="text-button" onClick={() => setListOpen(true)}>
                Show documents
              </button>
            </div>
          )}
          {doc.isLoading && <p className="note">Loading the document…</p>}
          {doc.isError && <p className="error-text">{(doc.error as Error).message}</p>}
          {doc.data && <DocumentView key={doc.data.id} doc={doc.data} />}
        </main>
      </div>
    </div>
  );
}

function DocumentView({ doc }: { doc: DatasetDocument }) {
  const figures = useMemo(() => documentFigures(doc), [doc]);
  const links = useMemo(
    () => (doc.docLevel ? docLinks(doc.docLevel.annotation) : []),
    [doc.docLevel],
  );
  const whole = links.filter((l) => l.sentences.length === 0);

  return (
    <article>
      <header className="doc-head">
        <h2>{doc.id}</h2>
        <p className="note">
          {doc.stage === "training"
            ? `Training set, ${doc.split} split`
            : "New document, parsed, not reviewed"}
          {doc.domain ? `, ${doc.domain}` : ""}
          {doc.source ? `, source ${doc.source}` : ""}
        </p>
      </header>

      <section className="doc-part" aria-labelledby="figures-title">
        <h3 id="figures-title">Document</h3>
        <div className="stat-row figures-row">
          <Figure value={figures.sentences} label="sentences" />
          <Figure value={figures.valid} label={`with a valid graph (of ${figures.sentences})`} />
          <Figure value={figures.nodes} label="nodes" />
          <Figure value={figures.relations} label="relations" />
          <Figure
            value={figures.alignedPct === null ? "–" : `${figures.alignedPct}%`}
            label="nodes aligned to words"
          />
          <Figure value={figures.links} label="document-level links" />
        </div>
      </section>

      <section className="doc-part" aria-labelledby="index-title">
        <h3 id="index-title">Sentences</h3>
        <p className="note">
          Each sentence below shows its graph, its alignments and the document-level links it takes
          part in. Select a number to jump to that sentence.
        </p>
        <table className="sentence-table">
          <thead>
            <tr>
              <th scope="col">#</th>
              <th scope="col">Sentence</th>
              <th scope="col">Nodes</th>
              <th scope="col">Links</th>
            </tr>
          </thead>
          <tbody>
            {doc.sentences.map((s) => {
              const n = s.index + 1;
              const count = links.filter((l) => l.sentences.includes(n)).length;
              return (
                <tr key={s.index}>
                  <td>
                    <a href={`#sentence-${n}`} className="index-link">
                      {n}
                    </a>
                  </td>
                  <td>{s.text}</td>
                  <td>{s.penman ? s.nodes.length : "none"}</td>
                  <td>{doc.docLevel ? count : "–"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {doc.docLevel && (
          <p className="note">
            Document-level annotations:{" "}
            {doc.docLevel.silver
              ? "silver, generated and checked, not reviewed by a person"
              : "reviewed"}
            {doc.docLevel.model ? `. Model: ${doc.docLevel.model}` : ""}.
          </p>
        )}
      </section>

      {doc.sentences.map((s) => (
        <SentenceBlock
          key={s.index}
          sentence={s}
          links={links}
          hasDocLevel={doc.docLevel !== null}
        />
      ))}

      {whole.length > 0 && (
        <section className="sentence-block" aria-labelledby="whole-title">
          <div className="sentence-gutter" aria-hidden />
          <div className="sentence-body">
            <h3 id="whole-title">Whole document</h3>
            <LinkTable rows={whole} />
          </div>
        </section>
      )}
    </article>
  );
}

function SentenceBlock({
  sentence,
  links,
  hasDocLevel,
}: {
  sentence: DatasetSentence;
  links: DocLink[];
  hasDocLevel: boolean;
}) {
  const n = sentence.index + 1;
  const own = links.filter((l) => l.sentences.includes(n));
  return (
    <section
      id={`sentence-${n}`}
      className="sentence-block"
      aria-labelledby={`sentence-title-${n}`}
    >
      <div className="sentence-gutter" aria-hidden>
        {n}
      </div>
      <div className="sentence-body">
        <h3 id={`sentence-title-${n}`} className="sentence-heading">
          Sentence {n}
        </h3>
        <p className="sentence-line">{sentence.text}</p>
        <p className="note">
          {sentence.penman
            ? `${sentence.nodes.length} nodes, ${sentence.edges.length} relations`
            : "No valid graph for this sentence."}
          {sentence.tier ? `. Tier: ${sentence.tier}` : ""}
        </p>

        <h4>Sentence-level graph</h4>
        {sentence.penman ? (
          <>
            <div className="graph-frame">
              <GraphView nodes={sentence.nodes} edges={sentence.edges} zoom={DEFAULT_ZOOM} />
            </div>
            <PenmanView code={sentence.penman} />
          </>
        ) : (
          <p className="note">No graph to show.</p>
        )}

        <h4>Alignments</h4>
        <AlignmentTable sentence={sentence} />

        <h4>Document-level annotations</h4>
        {!hasDocLevel ? (
          <p className="note">No document-level annotation exists for this document.</p>
        ) : own.length === 0 ? (
          <p className="note">No document-level link involves this sentence.</p>
        ) : (
          <LinkTable rows={own} />
        )}
      </div>
    </section>
  );
}

function Figure({ value, label }: { value: number | string; label: string }) {
  return (
    <div className="stat">
      <span className="stat-num">{value}</span>
      <span className="stat-label">{label}</span>
    </div>
  );
}

function AlignmentTable({ sentence }: { sentence: DatasetSentence }) {
  if (sentence.alignments === null) {
    return <p className="note">Alignment was not computed for this set.</p>;
  }
  if (sentence.alignments.length === 0) {
    return <p className="note">This sentence has no graph, so there is nothing to align.</p>;
  }
  return (
    <table className="align-table">
      <thead>
        <tr>
          <th scope="col">Node</th>
          <th scope="col">Position</th>
          <th scope="col">Words</th>
        </tr>
      </thead>
      <tbody>
        {sentence.alignments.map((a) => (
          <tr key={a.node}>
            <td>
              <code>{a.node}</code>
            </td>
            <td>
              <code>{a.start === 0 ? "0" : `${a.start}-${a.end}`}</code>
            </td>
            <td>{a.words || "no word"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function LinkTable({ rows }: { rows: DocLink[] }) {
  return (
    <>
      <table className="align-table">
        <thead>
          <tr>
            <th scope="col">Type</th>
            <th scope="col">Link</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td>{r.group}</td>
              <td>
                <code>{r.text}</code>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

// Figures shown first, for the whole document. Counted from the bundle, so they
// always match what the sentences show.
function documentFigures(doc: DatasetDocument) {
  let valid = 0;
  let nodes = 0;
  let relations = 0;
  let aligned = 0;
  let alignable = 0;
  for (const s of doc.sentences) {
    if (s.penman) valid++;
    nodes += s.nodes.length;
    relations += s.edges.length;
    for (const a of s.alignments ?? []) {
      alignable++;
      if (a.start > 0) aligned++;
    }
  }
  return {
    sentences: doc.sentences.length,
    valid,
    nodes,
    relations,
    alignedPct: alignable === 0 ? null : Math.round((100 * aligned) / alignable),
    links: doc.docLevel ? docLinks(doc.docLevel.annotation).length : 0,
  };
}

const LABELS: Record<string, string> = {
  temporal: "Temporal order",
  modal: "Author's commitment",
  coref: "Same entity",
  same_event: "Same event",
  relations: "Discourse relation",
  notes: "Note",
};

function labelFor(key: string): string {
  return LABELS[key] ?? key.replace(/_/g, " ");
}

interface DocLink {
  group: string;
  text: string;
  sentences: number[]; // sentence numbers (1-based) the link mentions; empty for whole-document notes
}

// One row per link. The identifiers in a link (s3c, s12p) carry the sentence
// number, so each sentence can show only the links it takes part in.
function docLinks(annotation: Record<string, unknown>): DocLink[] {
  const out: DocLink[] = [];
  for (const [key, value] of Object.entries(annotation)) {
    for (const text of entries(value)) {
      const sentences =
        key === "notes"
          ? []
          : [...new Set([...text.matchAll(/\bs(\d+)/g)].map((m) => Number(m[1])))];
      out.push({ group: labelFor(key), text, sentences });
    }
  }
  return out;
}

// Turns one annotation value into readable lines, whatever its shape.
function entries(value: unknown): string[] {
  if (value === null || value === undefined) return [];
  if (typeof value === "string") return value ? [value] : [];
  if (Array.isArray(value)) return value.flatMap((v) => entries(v));
  if (typeof value === "object") {
    const o = value as Record<string, unknown>;
    if ("event" in o && "rel" in o && "other" in o) return [`${o.event} ${o.rel} ${o.other}`];
    if ("source" in o && "strength" in o && "event" in o)
      return [`${o.source} ${o.strength} ${o.event}`];
    if ("rel" in o && "from" in o && "to" in o)
      return [`${o.from} ${o.rel} ${o.to}${o.cue ? ` (cue: ${o.cue})` : ""}`];
    return [JSON.stringify(value)];
  }
  return [String(value)];
}
