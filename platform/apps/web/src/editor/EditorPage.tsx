import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import type { Profile } from "@semproj/contracts";
import {
  useCreateDocument,
  useCreatePrompt,
  useDocuments,
  useDocument,
  useAnalyzeDocument,
  usePreviewEdit,
  usePrompts,
  useUpdateDocument,
  useRuns,
  useTrace,
  getLastRunId,
  setLastRunId,
} from "../lib/hooks";
import { ApiError } from "../lib/api";
import { DEFAULT_ZOOM, GraphView, ZoomControls } from "../graph/GraphView";
import {
  LINK_TYPES,
  buildDocumentGraph,
  documentLinks,
  documentPenman,
  type DocLink,
  type LinkType,
} from "../graph/document-graph";
import type { EditPreview, SentenceGraph, StoredAnalysis } from "@semproj/contracts";

// Autosave delay after the last keystroke, in milliseconds.
const AUTOSAVE_MS = 1000;

// Graph pane: one sentence or the whole document; drawn as a graph or as PENMAN.
type GraphFormat = "graph" | "penman";
import { DebugPanel } from "./DebugPanel";

// View modes: compare the plain-text edition against the graph-assisted one.
type ViewMode = "text" | "split" | "graph";
export function EditorPage() {
  const params = useParams<{ documentId?: string }>();
  const navigate = useNavigate();
  const documents = useDocuments();
  const documentId = params.documentId ?? documents.data?.[0]?.id ?? null;
  const document = useDocument(documentId);

  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [dirty, setDirty] = useState(false);
  // Debug panel starts collapsed so the graph gets the vertical space; open it from its header.
  const [showDebug, setShowDebug] = useState(false);
  const [graphFormat, setGraphFormat] = useState<GraphFormat>("graph");
  const [graphZoom, setGraphZoom] = useState<number>(DEFAULT_ZOOM);
  const [graphExpanded, setGraphExpanded] = useState(false);
  // Escape leaves the full-size graph.
  useEffect(() => {
    if (!graphExpanded) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setGraphExpanded(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [graphExpanded]);
  const [view, setView] = useState<ViewMode>("split");
  const [promptText, setPromptText] = useState("");
  const [docMenuOpen, setDocMenuOpen] = useState(false);

  // Load text into the form when the document changes (not on every refetch).
  useEffect(() => {
    if (document.data) {
      setText(document.data.text);
      setTitle(document.data.title);
      setDirty(false);
    }
  }, [document.data?.id]);

  const create = useCreateDocument();
  const update = useUpdateDocument(documentId);
  const analyze = useAnalyzeDocument(documentId);
  const preview = usePreviewEdit(documentId);
  const [previewOpen, setPreviewOpen] = useState(false);
  const prompts = usePrompts(documentId);
  const sendPrompt = useCreatePrompt(documentId);

  const sentences = document.data?.sentences ?? [];
  const canDebug = documentId !== null && getLastRunId(documentId) !== null;

  // Document-level links drawn on the graph, one switch per type.
  const [shownLinks, setShownLinks] = useState<Record<LinkType, boolean>>({
    temporal: true,
    modal: true,
    coref: true,
    sameEvent: true,
    relations: true,
  });
  const allLinks = useMemo(
    () =>
      document.data?.analysis ? documentLinks(document.data.analysis.annotation, sentences) : [],
    [document.data?.analysis, sentences],
  );
  const drawnLinks = useMemo(
    () => allLinks.filter((l) => shownLinks[l.type]),
    [allLinks, shownLinks],
  );

  // Seconds since the analysis started, shown while it runs (it can take minutes).
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    if (!analyze.isPending) return;
    const started = Date.now();
    setElapsed(0);
    const id = window.setInterval(
      () => setElapsed(Math.round((Date.now() - started) / 1000)),
      1000,
    );
    return () => window.clearInterval(id);
  }, [analyze.isPending]);

  // Analysing again replaces the graphs and links of the document: ask first.
  const runAnalysis = () => {
    const replacing =
      document.data?.analysis != null || sentences.some((s) => s.status === "parsed");
    if (
      replacing &&
      !window.confirm(
        "Analysing again replaces the graphs and the document-level links of this document. Continue?",
      )
    ) {
      return;
    }
    analyze.mutate({ confirm: replacing });
  };

  const leave = () => {
    if (dirty && documentId !== null) update.mutate({ title: title || "Untitled", text });
  };

  const newDocument = (source: "pasted" | "written") => {
    leave();
    create.mutate(
      { title: source === "pasted" ? "Pasted document" : "Untitled", text: "", source },
      { onSuccess: (doc) => navigate(`/editor/${doc.id}`) },
    );
  };

  // No Save/Analyze buttons: after a short pause in typing the text is saved and
  // re-analyzed, so the graphs always match the stored text.
  const latest = useRef({ text, title });
  latest.current = { text, title };
  useEffect(() => {
    if (!dirty || documentId === null) return;
    const timer = window.setTimeout(() => {
      const sent = { title: title || "Untitled", text };
      update.mutate(sent, {
        onSuccess: (detail) => {
          // Only clear the flag if nothing changed while the save was in flight.
          const now = latest.current;
          if (now.text === sent.text && (now.title || "Untitled") === sent.title) setDirty(false);
          // Saving never calls the model: a save keeps the user's edits as they are. The
          // graphs are updated only by an explicit "Analyze document".
        },
      });
    }, AUTOSAVE_MS);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, title, dirty, documentId]);

  const saveStatus = update.isPending
    ? "Saving…"
    : dirty
      ? "Unsaved"
      : analyze.isPending
        ? "Analyzing…"
        : analyze.isError
          ? "Analysis failed"
          : "Saved";

  const submitPrompt = () => {
    const value = promptText.trim();
    if (!value) return;
    setPromptText("");
    sendPrompt.mutate(value);
  };

  return (
    <div className={graphExpanded ? "editor editor-v2 editor-full" : "editor editor-v2"}>
      <div className="editor-main">
        {documentId === null ? (
          <div className="editor-empty">
            <h2>No document open</h2>
            <p>Create a document or paste text to start.</p>
            <div className="editor-empty-actions">
              <button
                className="button primary"
                onClick={() => newDocument("written")}
                disabled={create.isPending}
              >
                New document
              </button>
              <button
                className="button"
                onClick={() => newDocument("pasted")}
                disabled={create.isPending}
              >
                Paste text
              </button>
            </div>
            {create.isError && <p className="error-text">{(create.error as Error).message}</p>}
          </div>
        ) : (
          <>
            <div className="editor-toolbar">
              <div className="doc-menu">
                <button
                  className={docMenuOpen ? "button doc-menu-btn open" : "button doc-menu-btn"}
                  onClick={() => setDocMenuOpen(!docMenuOpen)}
                >
                  Documents
                  <span className="doc-menu-count">{documents.data?.length ?? 0}</span>
                  <span className="doc-menu-caret" aria-hidden>
                    ▾
                  </span>
                </button>
                {docMenuOpen && (
                  <>
                    <div className="doc-menu-backdrop" onClick={() => setDocMenuOpen(false)} />
                    <div className="doc-menu-panel">
                      <div className="rail-actions">
                        <button
                          className="button small"
                          onClick={() => {
                            setDocMenuOpen(false);
                            newDocument("written");
                          }}
                        >
                          New
                        </button>
                        <button
                          className="button small"
                          onClick={() => {
                            setDocMenuOpen(false);
                            newDocument("pasted");
                          }}
                        >
                          Paste text
                        </button>
                      </div>
                      <ul className="doc-list">
                        {(documents.data ?? []).map((doc) => (
                          <li key={doc.id}>
                            <button
                              className={doc.id === documentId ? "doc-item active" : "doc-item"}
                              onClick={() => {
                                setDocMenuOpen(false);
                                if (doc.id !== documentId) {
                                  leave();
                                  navigate(`/editor/${doc.id}`);
                                }
                              }}
                            >
                              {doc.title}
                              <span className="doc-meta">{doc.sentenceCount} sentences</span>
                            </button>
                          </li>
                        ))}
                        {documents.data?.length === 0 && (
                          <li className="doc-meta">No documents yet.</li>
                        )}
                      </ul>
                    </div>
                  </>
                )}
              </div>
              <input
                className="title-input"
                value={title}
                onChange={(e) => {
                  setTitle(e.target.value);
                  setDirty(true);
                }}
                placeholder="Document title"
              />
              <span
                className={`save-status ${saveStatus === "Unsaved" ? "unsaved" : ""}`}
                title={analyze.isError ? (analyze.error as Error).message : undefined}
                aria-live="polite"
              >
                {saveStatus}
              </span>
              <button
                type="button"
                className="button small"
                onClick={() => runAnalysis()}
                disabled={analyze.isPending || dirty || documentId === null}
                title={
                  dirty
                    ? "Wait until the text is saved"
                    : "Parse every sentence and find the document-level links"
                }
              >
                {analyze.isPending ? `Analyzing… ${elapsed}s` : "Analyze document"}
              </button>
              {view !== "text" && (
                <>
                  <Segmented<GraphFormat>
                    label="Graph format"
                    value={graphFormat}
                    onChange={setGraphFormat}
                    options={[
                      { value: "graph", label: "Graph" },
                      { value: "penman", label: "PENMAN" },
                    ]}
                  />
                  {graphFormat === "graph" && (
                    <ZoomControls zoom={graphZoom} onChange={setGraphZoom} />
                  )}
                  <button
                    type="button"
                    className="expand-graph"
                    aria-pressed={graphExpanded}
                    onClick={() => setGraphExpanded((v) => !v)}
                    title={
                      graphExpanded ? "Back to the editor (Esc)" : "Show the graph at full size"
                    }
                    aria-label={graphExpanded ? "Exit full size" : "Show the graph at full size"}
                  >
                    <svg
                      viewBox="0 0 16 16"
                      width="16"
                      height="16"
                      aria-hidden="true"
                      focusable="false"
                    >
                      {graphExpanded ? (
                        <path d="M6 2v4H2M10 2v4h4M10 14v-4h4M6 14v-4H2" />
                      ) : (
                        <path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4" />
                      )}
                    </svg>
                  </button>
                </>
              )}
              <div className="view-toggle" role="tablist" aria-label="View mode">
                {(["text", "split", "graph"] as const).map((mode) => (
                  <button
                    key={mode}
                    role="tab"
                    aria-selected={view === mode}
                    className={view === mode ? "view-tab active" : "view-tab"}
                    onClick={() => setView(mode)}
                    title={
                      mode === "text"
                        ? "Plain text edition, no graph"
                        : mode === "split"
                          ? "Text and graph side by side"
                          : "Graph focus"
                    }
                  >
                    {mode === "text" ? "Text" : mode === "split" ? "Split" : "Graph"}
                  </button>
                ))}
              </div>
            </div>

            <div className={`editor-panes view-${view}`}>
              <textarea
                className="text-input"
                value={text}
                onChange={(e) => {
                  setText(e.target.value);
                  setDirty(true);
                }}
                placeholder="Write here, or paste a text…"
                rows={10}
              />
              {view !== "text" && (
                <div className="pane-graph">
                  {document.data?.analysis && (
                    <DocumentLinks
                      analysis={document.data.analysis}
                      counts={countByType(allLinks)}
                      shown={shownLinks}
                      onToggle={(type) =>
                        setShownLinks((prev) => ({ ...prev, [type]: !prev[type] }))
                      }
                    />
                  )}
                  <GraphPane
                    title={title}
                    sentences={sentences}
                    format={graphFormat}
                    links={drawnLinks}
                    zoom={graphZoom}
                    parseError={analyze.isError ? (analyze.error as Error).message : null}
                  />
                  {documentId !== null && (
                    <DebugPanelWrapper
                      documentId={documentId}
                      canDebug={canDebug}
                      showDebug={showDebug}
                      setShowDebug={setShowDebug}
                    />
                  )}
                </div>
              )}
            </div>

            <PromptBar
              value={promptText}
              onChange={setPromptText}
              onSubmit={submitPrompt}
              onPreview={() => {
                setPreviewOpen(true);
                preview.mutate({ prompt: promptText.trim() });
              }}
              previewOpen={previewOpen}
              onClosePreview={() => setPreviewOpen(false)}
              previewing={preview.isPending}
              previewResult={preview.data ?? null}
              previewError={preview.isError ? (preview.error as Error).message : null}
              previewNeedsAnalysis={
                preview.error instanceof ApiError && preview.error.code === "NOT_ANALYZED"
              }
              onAnalyze={() => runAnalysis()}
              analyzing={analyze.isPending}
              prompts={prompts.data ?? []}
              pending={sendPrompt.isPending}
              error={sendPrompt.isError ? (sendPrompt.error as Error).message : null}
            />
          </>
        )}
      </div>
    </div>
  );
}

// The document-level links of the last analysis. A prediction from models trained on silver labels.
function countByType(links: DocLink[]): Record<LinkType, number> {
  const counts: Record<LinkType, number> = {
    temporal: 0,
    modal: 0,
    coref: 0,
    sameEvent: 0,
    relations: 0,
  };
  for (const l of links) counts[l.type] += 1;
  return counts;
}

function DocumentLinks({
  analysis,
  counts,
  shown,
  onToggle,
}: {
  analysis: StoredAnalysis;
  counts: Record<LinkType, number>;
  shown: Record<LinkType, boolean>;
  onToggle: (type: LinkType) => void;
}) {
  const a = analysis.annotation;
  const count =
    a.temporal.length + a.modal.length + a.coref.length + a.sameEvent.length + a.relations.length;
  return (
    <details className="doc-links" open>
      <summary>
        Document-level links: {count}
        <span className="doc-meta">
          {" "}
          prediction from models trained on silver labels · analysed{" "}
          {new Date(analysis.analyzedAt).toLocaleString()} in {Math.round(analysis.seconds)} s
        </span>
      </summary>
      <div className="doc-links-switches" role="group" aria-label="Links drawn on the graph">
        {LINK_TYPES.map(({ type, label }) => (
          <label key={type} className={`link-switch link-switch-${type}`}>
            <input type="checkbox" checked={shown[type]} onChange={() => onToggle(type)} />
            {label} <span className="doc-meta">{counts[type]}</span>
          </label>
        ))}
      </div>
      {count === 0 ? (
        <p className="doc-meta">The model found no links in this document.</p>
      ) : (
        <dl className="doc-links-list">
          {a.temporal.length > 0 && (
            <>
              <dt>Temporal</dt>
              <dd>
                {a.temporal.map((t, i) => (
                  <div key={i}>
                    {t.event} {t.rel} {t.other}
                  </div>
                ))}
              </dd>
            </>
          )}
          {a.modal.length > 0 && (
            <>
              <dt>Modal</dt>
              <dd>
                {a.modal.map((m, i) => (
                  <div key={i}>
                    {m.event}: {m.strength} (source {m.source})
                  </div>
                ))}
              </dd>
            </>
          )}
          {a.coref.length > 0 && (
            <>
              <dt>Same entity</dt>
              <dd>
                {a.coref.map((chain, i) => (
                  <div key={i}>{chain.join(", ")}</div>
                ))}
              </dd>
            </>
          )}
          {a.sameEvent.length > 0 && (
            <>
              <dt>Same event</dt>
              <dd>
                {a.sameEvent.map((chain, i) => (
                  <div key={i}>{chain.join(", ")}</div>
                ))}
              </dd>
            </>
          )}
          {a.relations.length > 0 && (
            <>
              <dt>Relations</dt>
              <dd>
                {a.relations.map((r, i) => (
                  <div key={i}>
                    {r.from} {r.rel} {r.to}
                    {r.cue ? ` (cue: ${r.cue})` : ""}
                  </div>
                ))}
              </dd>
            </>
          )}
        </dl>
      )}
      {analysis.problems.length > 0 && (
        <>
          <p className="doc-meta">Validator messages:</p>
          <ul>
            {analysis.problems.map((p, i) => (
              <li key={i}>{p}</li>
            ))}
          </ul>
        </>
      )}
    </details>
  );
}

// The graph of the whole document: every parsed sentence, connected in reading order.
function GraphPane({
  title,
  sentences,
  format,
  zoom,
  parseError,
  links,
}: {
  title: string;
  sentences: SentenceGraph[];
  format: GraphFormat;
  zoom: number;
  parseError: string | null;
  links: DocLink[];
}) {
  const doc = useMemo(() => buildDocumentGraph(title, sentences), [title, sentences]);
  return (
    <>
      {parseError && <p className="error-text">{parseError}</p>}
      {format === "graph" ? (
        sentences.length === 0 ? (
          <p className="graph-empty">No sentences yet. Write a sentence and it appears here.</p>
        ) : (
          <GraphView nodes={doc.nodes} edges={doc.edges} zoom={zoom} links={links} />
        )
      ) : (
        <pre className="penman-block">
          {sentences.length ? documentPenman(sentences) : "No sentences yet."}
        </pre>
      )}
    </>
  );
}

// Two-option segmented control (scope / format).
function Segmented<T extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: T;
  onChange: (v: T) => void;
  options: Array<{ value: T; label: string }>;
}) {
  return (
    <div className="view-toggle" role="tablist" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          aria-selected={value === o.value}
          className={value === o.value ? "view-tab active" : "view-tab"}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

// The prompt bar as a mini chat: prompts you send stay as a thread, each with
// the assistant's receipt. Prompts are registered by the API; the model pipeline
// is not connected yet, so they show as "received".
// A read-only suggestion from the editor service: what the prompt would change, and how each
// sentence would read after it. Nothing here is applied or stored.
type PreviewTarget = { index: number; role: string; nodes?: string[]; reasons?: string[] };
type PreviewItem = {
  index: number;
  var: string;
  before: { text: string };
  after: { text: string | null };
  report: { ok: boolean; notes: string[] };
};
type PreviewSite = { index: number; var: string; concept: string };
type PreviewEdit = {
  tool: string;
  confidence: number;
  request: string;
  preview_status: string;
  preview_note?: string | null;
  notes: string[];
  alternatives?: Array<{ tool: string; score: number }>;
  targets: PreviewTarget[];
  sites?: PreviewSite[];
  preserve?: number[];
  previews: PreviewItem[];
};

// What the editor is about to do, in plain words.
const ACTION_LABELS: Record<string, string> = {
  change_name: "Change a name",
  change_concept: "Change a concept",
  change_frame: "Change the action",
  set_quantity: "Change a quantity",
  set_polarity: "Change negation",
  set_aspect: "Change aspect",
  set_person_number: "Change person or number",
  change_role: "Change a role",
  add_subgraph: "Add content",
  remove_subgraph: "Remove content",
  replace_subgraph: "Replace content",
  clarify: "Ask for clarification",
};
type OperationPreview = {
  operation: { tool: string; index: number; node?: string };
  index: number;
  report: { ok: boolean; notes: string[] };
};

function EditPreviewPanel({ result, onClose }: { result: EditPreview; onClose: () => void }) {
  const edits = result.edits as unknown as PreviewEdit[];
  const operations = result.operation_previews as unknown as OperationPreview[];
  return (
    <section className="edit-preview" aria-label="Suggested edit (read-only)">
      <div className="edit-preview-head">
        <span className="prompt-title">Suggested edit</span>
        <span className="prompt-sub">read-only: nothing is changed or stored</span>
        <button type="button" className="button small" onClick={onClose}>
          Close
        </button>
      </div>
      {result.notes.map((n, i) => (
        <p key={i} className="note">
          {n}
        </p>
      ))}
      {edits.length === 0 && <p className="note">No edit was found for this prompt.</p>}
      {edits.map((edit, i) => (
        <article key={i} className="edit-item">
          <h4>
            {ACTION_LABELS[edit.tool] ?? edit.tool}{" "}
            <span className="doc-meta">
              {edit.tool} · confidence {Math.round(edit.confidence * 100)}%
            </span>
          </h4>
          <p className="note">“{edit.request}”</p>
          {edit.targets.length > 0 && (
            <div className="edit-affected">
              <div className="edit-change-label">Affected sentences</div>
              {edit.targets.map((t) => {
                const sites = (edit.sites ?? []).filter((site) => site.index === t.index);
                return (
                  <div key={t.index} className="edit-target">
                    <strong>Sentence {t.index + 1}</strong>{" "}
                    <span className="doc-meta">
                      {t.role === "direct"
                        ? "named by the request"
                        : t.role === "linked"
                          ? "linked by a document-level link"
                          : t.role}
                    </span>
                    {t.nodes && t.nodes.length > 0 && (
                      <div className="note">
                        Nodes:{" "}
                        {t.nodes
                          .map((v) => {
                            const site = sites.find((x) => x.var === v);
                            return site ? `${v} (${site.concept})` : v;
                          })
                          .join(", ")}
                      </div>
                    )}
                    {t.reasons && t.reasons.length > 0 && (
                      <div className="doc-meta">why: {t.reasons.join(" · ")}</div>
                    )}
                  </div>
                );
              })}
              {edit.preserve && edit.preserve.length > 0 && (
                <p className="note">
                  Kept as is: sentence{edit.preserve.length > 1 ? "s" : ""}{" "}
                  {edit.preserve.map((i) => i + 1).join(", ")}
                </p>
              )}
            </div>
          )}
          {edit.alternatives && edit.alternatives.length > 0 && (
            <p className="doc-meta">
              Other options:{" "}
              {edit.alternatives
                .map((a) => `${ACTION_LABELS[a.tool] ?? a.tool} (${Math.round(a.score * 100)}%)`)
                .join(", ")}
            </p>
          )}
          {edit.preview_status !== "ready" && (
            <p className="note">
              The sentences are found, but the exact change is not chosen yet, so there is no text
              preview for this edit.
            </p>
          )}
          {edit.previews.map((pv, j) => (
            <div key={j} className="edit-change">
              <div className="edit-change-label">Sentence {pv.index + 1}</div>
              <div className="edit-before">{pv.before.text}</div>
              <div className="edit-after">
                {pv.after.text ?? (
                  <span className="note">
                    text not regenerated for this edit; the graph changes only
                  </span>
                )}
              </div>
              {pv.report.notes.map((n, k) => (
                <p key={k} className="note">
                  {n}
                </p>
              ))}
            </div>
          ))}
          {edit.preview_status === "ready" &&
            edit.notes.map((n, k) => (
              <p key={k} className="note">
                {n}
              </p>
            ))}
        </article>
      ))}
      {operations.length > 0 && (
        <div className="edit-item">
          <h4>Graph changes</h4>
          {operations.map((op, i) => (
            <p key={i} className="note">
              {op.operation.tool} on sentence {op.index + 1}
              {op.operation.node ? ` (node ${op.operation.node})` : ""}:{" "}
              {op.report.notes.join(" ") || (op.report.ok ? "ok" : "rejected")}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}

function PromptBar({
  value,
  onChange,
  onSubmit,
  onPreview,
  previewing,
  previewResult,
  previewOpen,
  onClosePreview,
  previewError,
  previewNeedsAnalysis,
  onAnalyze,
  analyzing,
  prompts,
  pending,
  error,
}: {
  value: string;
  onChange: (v: string) => void;
  onSubmit: () => void;
  onPreview: () => void;
  previewing: boolean;
  previewResult: EditPreview | null;
  previewOpen: boolean;
  onClosePreview: () => void;
  previewError: string | null;
  previewNeedsAnalysis: boolean;
  onAnalyze: () => void;
  analyzing: boolean;
  prompts: Array<{ id: string; text: string; status: string; createdAt: string }>;
  pending: boolean;
  error: string | null;
}) {
  const thread = [...prompts].reverse().slice(-5);
  return (
    <div className="prompt-bar">
      <div className="prompt-header">
        <span className="prompt-title">Assistant</span>
        <span className="prompt-sub">
          Preview shows the editor's suggestion; nothing is applied or stored yet
        </span>
      </div>

      {previewError && (
        <p className="error-text">
          {previewError}
          {previewNeedsAnalysis && (
            <button
              type="button"
              className="button small"
              onClick={onAnalyze}
              disabled={analyzing}
              style={{ marginLeft: 10 }}
            >
              {analyzing ? "Analyzing…" : "Analyze document"}
            </button>
          )}
        </p>
      )}
      {previewResult && previewOpen && (
        <EditPreviewPanel result={previewResult} onClose={onClosePreview} />
      )}

      {thread.length > 0 && (
        <ul className="prompt-thread">
          {thread.map((p) => (
            <li key={p.id} className="prompt-msg">
              <div className="bubble bubble-user">{p.text}</div>
              <div className="bubble bubble-bot">
                <svg
                  viewBox="0 0 24 24"
                  width="12"
                  height="12"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden
                >
                  <path d="M4 12.5 9.5 18 20 6.5" />
                </svg>
                <span>
                  Received{p.status === "received" ? " — queued for the editing pipeline" : ""}
                </span>
                <span className="prompt-time">
                  {new Date(p.createdAt).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="prompt-row">
        <span className="prompt-input-icon" aria-hidden>
          <svg
            viewBox="0 0 24 24"
            width="16"
            height="16"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M12 4v10m0 0 4-4m-4 4-4-4" />
            <path d="M5 18h14" />
          </svg>
        </span>
        <input
          className="prompt-input"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.nativeEvent.isComposing) onSubmit();
          }}
          placeholder='Ask the editor… e.g. "make paragraph 2 more concise"'
        />
        <button
          className="button small"
          onClick={onPreview}
          disabled={previewing || !value.trim()}
          title="Show what the editor would change. Nothing is applied."
        >
          {previewing ? "Previewing…" : "Preview"}
        </button>
        <button
          className="button primary send-btn"
          onClick={onSubmit}
          disabled={pending || !value.trim()}
        >
          Send
          <svg
            viewBox="0 0 24 24"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden
          >
            <path d="M4.5 12 20 4.5 15.5 20l-4-6.5Z" />
            <path d="M11.5 13.5 20 4.5" />
          </svg>
        </button>
      </div>
      {error && <p className="error-text">{error}</p>}
    </div>
  );
}

function DebugPanelWrapper({
  documentId,
  canDebug,
  showDebug,
  setShowDebug,
}: {
  documentId: string;
  canDebug: boolean;
  showDebug: boolean;
  setShowDebug: (v: boolean) => void;
}) {
  const runs = useRuns(documentId);
  const lastRunId = getLastRunId(documentId);
  const [runId, setRunId] = useState<string | null>(lastRunId);

  useEffect(() => {
    if (lastRunId) setRunId(lastRunId);
  }, [lastRunId]);

  return (
    <DebugPanel
      documentId={documentId}
      runId={runId}
      runs={runs.data ?? []}
      onPickRun={setRunId}
      showDebug={showDebug}
      setShowDebug={setShowDebug}
      canDebug={canDebug}
    />
  );
}
