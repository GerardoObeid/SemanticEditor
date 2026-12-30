import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import type {
  DatasetAttribution,
  DatasetDocument,
  DatasetDocumentSummary,
  DatasetSentence,
  GraphEdge,
  GraphNode,
  StoredAnalysis,
} from "@semproj/contracts";
import {
  useDatasetCatalog,
  useDatasetDocument,
  useDatasetExpansion,
  useDatasetStats,
  useProfile,
} from "../lib/hooks";
import { setConcept, setRole } from "../graph/penman-edit";
import { HighlightedText } from "./HighlightedText";
import { NodeInspector } from "./NodeInspector";
import { ReviewTray, newMark, niceLicence, type Mark } from "./ReviewForm";
import { DatasetStatistics, SET_LABEL } from "./DatasetStats";
import { DEFAULT_ZOOM, GraphView, ZoomControls } from "../graph/GraphView";
import { UmrText } from "../graph/UmrText";
import {
  LINK_TYPES,
  buildDocumentGraph,
  documentLinks,
  documentPenman,
  type LinkAnnotation,
  type LinkType,
} from "../graph/document-graph";
import { PenmanView } from "../app/LandingDemoGraph";
import { compactPenman, formatPenman } from "../graph/format-penman";
import { Section } from "../app/Section";

// Dataset: our documents, read-only for now. When a document
// is selected, the page always shows the same order: basic figures of the document,
// then the selected sentence with its sentence-level graph, its alignments and its
// document-level annotations. Annotation comes later.

export function DatasetPage() {
  const profile = useProfile();
  const params = useParams<{ documentId?: string }>();
  const navigate = useNavigate();
  const catalog = useDatasetCatalog();
  const expansion = useDatasetExpansion();
  const stats = useDatasetStats();
  // The document list takes room from the three columns: it starts folded on smaller screens.
  const [listOpen, setListOpen] = useState(() => window.innerWidth >= 1700);
  const reviewedDocs = catalog.data?.documents ?? [];
  const modelDocs = expansion.data?.documents ?? [];
  // Which set is shown. A document opened by its address decides it (the ids of the sets differ).
  const [chosen, setChosen] = useState<"reviewed" | "model" | null>(null);
  const set: "reviewed" | "model" =
    chosen ??
    (params.documentId && modelDocs.some((d) => d.id === params.documentId) ? "model" : "reviewed");
  const documents = set === "model" ? modelDocs : reviewedDocs;
  const selectedId =
    params.documentId && documents.some((d) => d.id === params.documentId)
      ? params.documentId
      : (documents[0]?.id ?? null);
  const doc = useDatasetDocument(selectedId);
  const canReview = Boolean(profile.data?.permissions.includes("review"));

  if (catalog.isLoading) return <p className="page-loading">Loading the dataset…</p>;
  if (catalog.isError) {
    return (
      <div className="dataset">
        <h1>Dataset</h1>
        <p className="error-text">{(catalog.error as Error).message}</p>
      </div>
    );
  }

  const pick = (next: "reviewed" | "model") => {
    setChosen(next);
    navigate("/dataset");
  };

  return (
    <div className="dataset">
      <header className="dataset-head">
        <h1>Dataset</h1>
        <p className="lede">
          {reviewedDocs.length} documents were reviewed. {modelDocs.length} more are the direct
          output of the models and have not been reviewed. Read each sentence with its graph, its
          word alignment and the links between sentences. Nothing here is edited yet.
        </p>
      </header>

      {stats.data && <DatasetStatistics stats={stats.data} />}
      {stats.isError && <p className="error-text">{(stats.error as Error).message}</p>}

      <div className="set-switch" role="tablist" aria-label="Which documents to read">
        <button
          role="tab"
          aria-selected={set === "reviewed"}
          className={set === "reviewed" ? "view-tab active" : "view-tab"}
          onClick={() => pick("reviewed")}
        >
          {SET_LABEL.reviewed} · {reviewedDocs.length} documents
        </button>
        <button
          role="tab"
          aria-selected={set === "model"}
          className={set === "model" ? "view-tab active" : "view-tab"}
          onClick={() => pick("model")}
        >
          {SET_LABEL.model} · {modelDocs.length} documents
        </button>
      </div>
      {set === "model" && (
        <p className="set-banner set-banner-model" role="note">
          These graphs, alignments and links are the direct output of the models. No person has
          checked them.
        </p>
      )}
      {expansion.isError && set === "model" && (
        <p className="error-text">{(expansion.error as Error).message}</p>
      )}

      <div className={listOpen ? "dataset-body" : "dataset-body list-hidden"}>
        {listOpen && (
          <nav className="dataset-list" aria-label="Documents">
            <div className="dataset-list-bar">
              <span className={`set-badge set-badge-${set}`}>{SET_LABEL[set]}</span>
            </div>
            <ul>
              {documents.map((d) => (
                <li key={d.id}>
                  <Link
                    to={`/dataset/${d.id}`}
                    onClick={() => setListOpen(false)}
                    className={d.id === selectedId ? "doc-link active" : "doc-link"}
                    aria-current={d.id === selectedId ? "page" : undefined}
                  >
                    <span className="doc-link-id">{d.id}</span>
                    <span className="doc-link-meta">{summaryLine(d)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        )}

        <section className="dataset-doc" aria-live="polite">
          {!listOpen && (
            <div className="dataset-list-bar">
              <button type="button" className="button small" onClick={() => setListOpen(true)}>
                Documents ▾
              </button>
            </div>
          )}
          {doc.isLoading && <p className="note">Loading the document…</p>}
          {doc.isError && <p className="error-text">{(doc.error as Error).message}</p>}
          {doc.data && <DocumentView key={doc.data.id} doc={doc.data} canReview={canReview} />}
        </section>
      </div>
    </div>
  );
}

function summaryLine(d: DatasetDocumentSummary): string {
  const bits: Array<string | null | undefined> = [
    d.origin === "model" ? d.group : [d.split, d.domain].filter(Boolean).join(", "),
    `${d.sentenceCount} sentences`,
  ];
  if (d.origin === "model") {
    if ((d.invalidSentences ?? 0) > 0) bits.push(`${d.invalidSentences} without a graph`);
    if (d.problems && d.problems.length > 0) bits.push(`${d.problems.length} validator notes`);
  }
  return bits.filter(Boolean).join(", ");
}

function DocumentView({ doc, canReview }: { doc: DatasetDocument; canReview: boolean }) {
  const figures = useMemo(() => documentFigures(doc), [doc]);
  const links = useMemo(
    () => (doc.docLevel ? docLinks(doc.docLevel.annotation) : []),
    [doc.docLevel],
  );
  const whole = links.filter((l) => l.sentences.length === 0);
  const docGraph = useMemo(() => buildDocumentGraph(doc.id, doc.sentences), [doc]);
  const graphLinks = useMemo(
    () =>
      doc.docLevel ? documentLinks(doc.docLevel.annotation as LinkAnnotation, doc.sentences) : [],
    [doc],
  );
  // The document-level block of every sentence, written as the editor writes it.
  const docLevelBlocks = useMemo(() => {
    if (!doc.docLevel) return [];
    const graphs = doc.sentences.map((s) => ({
      sentenceId: s.uid,
      sentenceIndex: s.index,
      sentenceText: s.text,
      status: s.valid === false ? ("failed" as const) : ("parsed" as const),
      penman: s.penman ?? undefined,
      nodes: s.nodes,
      edges: s.edges,
      words: [],
      alignment: {},
    }));
    const text = documentPenman(graphs, doc.docLevel.annotation as StoredAnalysis["annotation"]);
    const marker = "# document level annotation:\n";
    return text.split(/\n\n\n(?=# :: snt\d+)/).map((part) => {
      const at = part.indexOf(marker);
      return at < 0 ? "" : `${marker}${part.slice(at + marker.length)}`;
    });
  }, [doc]);
  const fullText = useMemo(() => doc.sentences.map((s) => s.text).join(" "), [doc]);
  const [selected, setSelected] = useState(0);
  const [modal, setModal] = useState<"document" | null>(null);
  const current = doc.sentences[selected] ?? doc.sentences[0];
  const go = (index: number) => setSelected(Math.max(0, Math.min(doc.sentences.length - 1, index)));
  // ← and → move between sentences unless a field has the focus.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || e.metaKey || e.ctrlKey)
        return;
      if (e.key === "ArrowLeft") setSelected((i) => Math.max(0, i - 1));
      if (e.key === "ArrowRight") setSelected((i) => Math.min(doc.sentences.length - 1, i + 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [doc.sentences.length]);

  return (
    <article>
      <header className="doc-head">
        <h2>{doc.id}</h2>
        <p>
          <span className={`set-badge set-badge-${doc.origin}`}>{SET_LABEL[doc.origin]}</span>
        </p>
        <p className="note">
          {[
            doc.split ? `${doc.split} split` : null,
            doc.domain,
            doc.source ? `source ${doc.source}` : null,
            doc.licence ? `licence ${doc.licence}` : null,
          ]
            .filter(Boolean)
            .join(", ")}
        </p>
      </header>
      {doc.attribution && <SourceLine a={doc.attribution} />}

      <section className="doc-part" aria-labelledby="figures-title">
        <h3 id="figures-title">Document</h3>
        <div className="stat-row figures-row">
          <Figure value={figures.sentences} label="sentences" />
          <Figure value={figures.nodes} label="nodes" />
          <Figure value={figures.relations} label="relations" />
          <Figure
            value={figures.alignedPct === null ? "–" : `${figures.alignedPct}%`}
            label="nodes aligned to words"
          />
          <Figure value={figures.links} label="document-level links" />
        </div>
      </section>

      {doc.origin === "model" &&
        ((doc.problems?.length ?? 0) > 0 || (doc.leftOut?.length ?? 0) > 0) && (
          <section className="doc-part" aria-labelledby="checks-title">
            <h3 id="checks-title">Checks on this document</h3>
            {(doc.leftOut?.length ?? 0) > 0 && (
              <p className="note">
                Sentences with no valid graph, left out of the document graph:{" "}
                {doc.leftOut!.join(", ")}.
              </p>
            )}
            {(doc.problems?.length ?? 0) > 0 && (
              <>
                <p className="note">
                  Validator notes on the document-level links ({doc.problems!.length}):
                </p>
                <ul className="check-list">
                  {doc.problems!.map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              </>
            )}
          </section>
        )}

      <section className="doc-part" aria-labelledby="text-title">
        <h3 id="text-title">Full text</h3>
        <p className="full-text">{fullText}</p>
        <button
          type="button"
          className="text-button"
          onClick={() => setModal("document")}
          disabled={doc.sentences.length === 0}
        >
          See the graph of the whole document
        </button>
      </section>

      <section className="doc-part" aria-labelledby="sentence-title">
        <h3 id="sentence-title">Sentence</h3>
        <nav className="sentence-nav" aria-label="Choose a sentence">
          <button
            type="button"
            className="icon-button"
            aria-label="Previous sentence"
            title="Previous sentence (←)"
            onClick={() => go(selected - 1)}
            disabled={selected === 0}
          >
            ‹
          </button>
          <span className="note">
            Sentence {current ? current.index + 1 : 0} of {doc.sentences.length}
          </span>
          <button
            type="button"
            className="icon-button"
            aria-label="Next sentence"
            title="Next sentence (→)"
            onClick={() => go(selected + 1)}
            disabled={selected >= doc.sentences.length - 1}
          >
            ›
          </button>
        </nav>
        {current && (
          <SentenceWorkspace
            key={current.uid}
            doc={doc}
            sentence={current}
            hasDocLevel={doc.docLevel !== null}
            docLevelText={docLevelBlocks[current.index] ?? ""}
            canReview={canReview}
          />
        )}
      </section>

      {whole.length > 0 && (
        <section className="doc-part" aria-labelledby="whole-title">
          <h3 id="whole-title">Whole document</h3>
          <LinkTable rows={whole} />
        </section>
      )}

      {modal && (
        <DocumentGraphModal
          title={`${doc.id}: whole document`}
          nodes={docGraph.nodes}
          edges={docGraph.edges}
          links={graphLinks}
          sentenceCount={doc.sentences.length}
          onClose={() => setModal(null)}
        />
      )}
    </article>
  );
}

// Where the text comes from and under which licence it is released here.
function SourceLine({ a }: { a: DatasetAttribution }) {
  const work = a.title ? `${a.originalWork}: “${a.title}”` : a.originalWork;
  return (
    <p className="note source-line">
      Source:{" "}
      {a.url ? (
        <a href={a.url} target="_blank" rel="noreferrer">
          {work}
        </a>
      ) : (
        work
      )}
      {a.credit ? `, ${a.credit}` : ""}
      {a.contentLicence && (
        <>
          {", "}
          {a.licenceUrl ? (
            <a href={a.licenceUrl} target="_blank" rel="noreferrer">
              {a.contentLicence}
            </a>
          ) : (
            a.contentLicence
          )}
        </>
      )}
      {a.releaseLicence ? ` · Released here under ${niceLicence(a.releaseLicence)}` : ""}
    </p>
  );
}

// One sentence. The reviewer reads it in three columns (sentence level, alignments, and either the
// document level or the node picked), and what they note is collected in one comment below.
function SentenceWorkspace({
  doc,
  sentence,
  hasDocLevel,
  docLevelText,
  canReview,
}: {
  doc: DatasetDocument;
  sentence: DatasetSentence;
  hasDocLevel: boolean;
  docLevelText: string;
  canReview: boolean;
}) {
  const [node, setNode] = useState<string | null>(null);
  const [marks, setMarks] = useState<Mark[]>([]);
  const [proposed, setProposed] = useState("");
  const known = useMemo(() => new Set(sentence.nodes.map((n) => n.id)), [sentence]);
  return (
    <>
      <SentenceText sentence={sentence} node={node} />
      <div className="sentence-split">
        <section className="split-col" aria-labelledby="col-sentence">
          <h4 id="col-sentence">Sentence level</h4>
          <SentenceLevel sentence={sentence} node={node} known={known} onPick={setNode} />
        </section>
        <section className="split-col" aria-labelledby="col-align">
          <h4 id="col-align">Alignments</h4>
          <AlignmentTable sentence={sentence} selected={node} onPick={setNode} />
        </section>
        <section className="split-col" aria-labelledby="col-detail">
          <div className="col-tabs" role="tablist" aria-label="Detail">
            <button
              role="tab"
              id="col-detail"
              aria-selected={node !== null}
              className={node !== null ? "view-tab active" : "view-tab"}
              disabled={node === null}
              onClick={() => undefined}
            >
              Node{node ? ` ${node}` : ""}
            </button>
            <button
              role="tab"
              aria-selected={node === null}
              className={node === null ? "view-tab active" : "view-tab"}
              onClick={() => setNode(null)}
            >
              Document level
            </button>
          </div>
          {node !== null ? (
            <NodeInspector
              sentence={sentence}
              nodeId={node}
              canReview={canReview}
              onReport={(kind, frame) => {
                setMarks((prev) => [...prev, newMark(kind, node, frame)]);
                // a suggested frame is a real edit of the graph: the node takes that concept
                if (kind === "sense" && frame) {
                  const next = setConcept(proposed || sentence.penman || "", node, frame);
                  if (next) setProposed(next);
                }
              }}
              onRelabel={(child, from, to) => {
                const next = setRole(proposed || sentence.penman || "", node, child, from, to);
                if (!next) return false;
                setProposed(next);
                setMarks((prev) => [
                  ...prev.filter((m) => !(m.kind === "role" && m.node === node)),
                  newMark("role", node),
                ]);
                return true;
              }}
            />
          ) : !hasDocLevel ? (
            <p className="note">No document-level annotation exists for this document.</p>
          ) : docLevelText ? (
            <pre className="penman-block">
              <UmrText text={docLevelText} />
            </pre>
          ) : (
            <p className="note">No document-level link involves this sentence.</p>
          )}
        </section>
      </div>
      {canReview && (
        <ReviewTray
          doc={doc}
          sentence={sentence}
          marks={marks}
          onMarks={setMarks}
          proposed={proposed}
          onProposed={setProposed}
          onSaved={() => setMarks([])}
        />
      )}
    </>
  );
}

// The sentence, with the words of the picked node marked (its alignment).
function SentenceText({ sentence, node }: { sentence: DatasetSentence; node: string | null }) {
  const alignment = node ? sentence.alignments?.find((a) => a.node === node) : undefined;
  return (
    <HighlightedText
      text={sentence.text}
      tokens={sentence.tokens}
      start={alignment?.start}
      end={alignment?.end}
    />
  );
}

// The sentence-level graph in PENMAN: its notes, and the nodes can be picked from the text.
function SentenceLevel({
  sentence,
  node,
  known,
  onPick,
}: {
  sentence: DatasetSentence;
  node: string | null;
  known: Set<string>;
  onPick: (variable: string) => void;
}) {
  return (
    <>
      <p className="note">
        {sentence.valid === false
          ? "No valid graph for this sentence."
          : `${sentence.nodes.length} nodes, ${sentence.edges.length} relations`}
        {sentence.tier ? `. Tier: ${sentence.tier}` : ""}
        {sentence.decoder ? `. Decoder: ${sentence.decoder}` : ""}
        {sentence.unaligned ? `. ${sentence.unaligned} nodes without a word` : ""}
      </p>
      {sentence.graphSource && (
        <p className="sentence-flags">
          {sentence.graphSource.includes("agent")
            ? "Model output + automatic and agent fixes, not reviewed."
            : "Model output + automatic rule fixes, not reviewed."}
        </p>
      )}
      {(sentence.issues?.length ?? 0) > 0 && (
        <p className="sentence-issues">Gate issues: {sentence.issues!.join(", ")}</p>
      )}
      {(sentence.flags?.length ?? 0) > 0 && (
        <p className="sentence-flags">Flags: {sentence.flags!.join(", ")}</p>
      )}
      {sentence.penman ? (
        <PenmanView
          code={compactPenman(formatPenman(sentence.penman))}
          onPick={onPick}
          selected={node}
          known={known}
        />
      ) : (
        <p className="note">No graph to show.</p>
      )}
    </>
  );
}

// The whole document's graph in a window of its own. A sentence can be picked: its nodes stay
// lit, the rest fade, and the view moves to it. Closed with its button or Escape.
function DocumentGraphModal({
  title,
  nodes,
  edges,
  links,
  sentenceCount,
  onClose,
}: {
  title: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  links: ReturnType<typeof documentLinks>;
  sentenceCount: number;
  onClose: () => void;
}) {
  const [picked, setPicked] = useState<number | null>(null);
  // Document-level links on the graph, one switch per type (as in the editor).
  const [shown, setShown] = useState<Record<LinkType, boolean>>({
    temporal: true,
    modal: true,
    coref: true,
    sameEvent: true,
    relations: true,
  });
  const drawn = useMemo(() => links.filter((l) => shown[l.type]), [links, shown]);
  const [zoom, setZoom] = useState<number>(DEFAULT_ZOOM);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  // The anchor of a sentence and every node of its graph carry the sentence's prefix.
  const sentenceIds = (i: number) =>
    nodes.filter((n) => n.id === `sent-${i}` || n.id.startsWith(`s${i}:`)).map((n) => n.id);
  const highlight = picked === null ? undefined : sentenceIds(picked);
  const go = (i: number | null) =>
    setPicked(i === null ? null : Math.max(0, Math.min(sentenceCount - 1, i)));
  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <h3>{title}</h3>
          <nav className="modal-picker" aria-label="Choose a sentence">
            <button
              type="button"
              className="button small"
              onClick={() => go(null)}
              disabled={picked === null}
            >
              All
            </button>
            <button
              type="button"
              className="button small"
              onClick={() => go((picked ?? 0) - 1)}
              disabled={picked === 0}
            >
              ← Previous
            </button>
            <span className="note">
              {picked === null
                ? `${sentenceCount} sentences`
                : `Sentence ${picked + 1} of ${sentenceCount}`}
            </span>
            <button
              type="button"
              className="button small"
              onClick={() => go(picked === null ? 0 : picked + 1)}
              disabled={picked !== null && picked >= sentenceCount - 1}
            >
              Next →
            </button>
          </nav>
          <div className="doc-links-switches">
            {LINK_TYPES.map(({ type, label }) => (
              <label key={type} className={`link-switch link-switch-${type}`}>
                <input
                  type="checkbox"
                  checked={shown[type]}
                  onChange={() => setShown((prev) => ({ ...prev, [type]: !prev[type] }))}
                />
                {label}{" "}
                <span className="doc-meta">{links.filter((l) => l.type === type).length}</span>
              </label>
            ))}
          </div>
          <ZoomControls zoom={zoom} onChange={setZoom} />
          <button type="button" className="button small" onClick={onClose}>
            Close
          </button>
        </div>
        <div className="modal-graph">
          <GraphView
            nodes={nodes}
            edges={edges}
            zoom={zoom}
            onZoom={setZoom}
            links={drawn}
            highlight={highlight}
            centerOn={picked === null ? undefined : `sent-${picked}`}
          />
        </div>
      </div>
    </div>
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

function AlignmentTable({
  sentence,
  selected,
  onPick,
}: {
  sentence: DatasetSentence;
  selected: string | null;
  onPick: (node: string) => void;
}) {
  if (sentence.alignments === null) {
    return <p className="note">Alignment was not computed for this set.</p>;
  }
  if (sentence.alignments.length === 0) {
    return <p className="note">This sentence has no graph, so there is nothing to align.</p>;
  }
  return (
    <table className="align-table pick-table">
      <thead>
        <tr>
          <th scope="col">Node</th>
          <th scope="col">Position</th>
          <th scope="col">Words</th>
        </tr>
      </thead>
      <tbody>
        {[...sentence.alignments]
          .sort((x, y) =>
            x.start === 0 || y.start === 0
              ? (x.start === 0 ? 1 : 0) - (y.start === 0 ? 1 : 0)
              : x.start - y.start || x.end - y.end,
          )
          .map((a) => (
            <tr
              key={a.node}
              className={a.node === selected ? "picked" : undefined}
              tabIndex={0}
              aria-selected={a.node === selected}
              onClick={() => onPick(a.node)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onPick(a.node);
                }
              }}
            >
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
  let nodes = 0;
  let relations = 0;
  let aligned = 0;
  let alignable = 0;
  for (const s of doc.sentences) {
    nodes += s.nodes.length;
    relations += s.edges.length;
    for (const a of s.alignments ?? []) {
      alignable++;
      if (a.start > 0) aligned++;
    }
  }
  return {
    sentences: doc.sentences.length,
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
