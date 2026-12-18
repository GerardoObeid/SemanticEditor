import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate, useParams } from "react-router-dom";
import type { Profile } from "@semproj/contracts";
import {
  useCreateDocument,
  useDeleteDocument,
  useCreatePrompt,
  useDocuments,
  useDocument,
  useAnalyzeDocument,
  usePreviewEdit,
  usePrompts,
  useUpdateDocument,
  useTrace,
  setLastRunId,
} from "../lib/hooks";
import { ApiError } from "../lib/api";
import { DEFAULT_ZOOM, GraphView, ZoomControls } from "../graph/GraphView";
import { UmrText } from "../graph/UmrText";
import { EditHistory, EditPreviewPanel } from "./EditSuggestions";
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
  const [graphFormat, setGraphFormat] = useState<GraphFormat>("graph");
  const [graphZoom, setGraphZoom] = useState<number>(DEFAULT_ZOOM);
  const [fitKey, setFitKey] = useState(0);
  const [tidyKey, setTidyKey] = useState(0);
  const [graphExpanded, setGraphExpanded] = useState(false);
  // Escape leaves the full-size graph.
  useEffect(() => {
    if (!graphExpanded) return;
    const onKey = (e: KeyboardEvent) =>
      e.key === "Escape" && !e.defaultPrevented && setGraphExpanded(false);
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
  const remove = useDeleteDocument();
  const update = useUpdateDocument(documentId);
  const analyze = useAnalyzeDocument(documentId);
  const preview = usePreviewEdit(documentId);
  const [previewOpen, setPreviewOpen] = useState(false);
  const prompts = usePrompts(documentId);
  const sendPrompt = useCreatePrompt(documentId);

  const sentences = document.data?.sentences ?? [];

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

  const removeDocument = (id: string, name: string) => {
    if (!window.confirm(`Delete "${name}" and its graphs? This cannot be undone.`)) return;
    const next = (documents.data ?? []).find((d) => d.id !== id)?.id;
    if (id === documentId) setDirty(false);
    remove.mutate(id, {
      onSuccess: () => {
        if (id === documentId) navigate(next ? `/editor/${next}` : "/editor");
      },
    });
  };

  const expandButton = (
    <button
      type="button"
      className="expand-graph"
      aria-pressed={graphExpanded}
      onClick={() => setGraphExpanded((v) => !v)}
      title={graphExpanded ? "Back to the editor (Esc)" : "Show the graph at full size"}
      aria-label={graphExpanded ? "Exit full size" : "Show the graph at full size"}
    >
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
        {graphExpanded ? (
          <path d="M6 2v4H2M10 2v4h4M10 14v-4h4M6 14v-4H2" />
        ) : (
          <path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4" />
        )}
      </svg>
    </button>
  );

  const newDocument = () => {
    leave();
    create.mutate(
      { title: "Untitled", text: "", source: "written" },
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
                onClick={() => newDocument()}
                disabled={create.isPending}
              >
                New document
              </button>
            </div>
            {create.isError && <p className="error-text">{(create.error as Error).message}</p>}
          </div>
        ) : (
          <>
            <div className="editor-toolbar">
              <div className="toolbar-row">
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
                              newDocument();
                            }}
                          >
                            New
                          </button>
                        </div>
                        <ul className="doc-list">
                          {(documents.data ?? []).map((doc) => (
                            <li key={doc.id} className="doc-row">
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
                              <button
                                type="button"
                                className="doc-delete"
                                aria-label={`Delete ${doc.title}`}
                                title="Delete document"
                                disabled={remove.isPending}
                                onClick={() => removeDocument(doc.id, doc.title)}
                              >
                                <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden>
                                  <path
                                    d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.5 8.5h6l.5-8.5M7 7v4M9 7v4"
                                    fill="none"
                                    stroke="currentColor"
                                    strokeWidth="1.3"
                                    strokeLinecap="round"
                                    strokeLinejoin="round"
                                  />
                                </svg>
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
                  className="button primary small"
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
              </div>
              <div className="toolbar-row">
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
                      {mode === "text" ? "Text" : mode === "split" ? "Split" : "Graph only"}
                    </button>
                  ))}
                </div>
                <span className="toolbar-spacer" />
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
                      <ZoomControls
                        zoom={graphZoom}
                        onChange={setGraphZoom}
                        onFit={() => {
                          setTidyKey((k) => k + 1);
                          setFitKey((k) => k + 1);
                        }}
                      />
                    )}
                  </>
                )}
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
                  <GraphPane
                    title={title}
                    sentences={sentences}
                    format={graphFormat}
                    links={drawnLinks}
                    zoom={graphZoom}
                    onZoom={setGraphZoom}
                    fitKey={fitKey}
                    physics
                    resetKey={tidyKey}
                    corner={expandButton}
                    parseError={analyze.isError ? (analyze.error as Error).message : null}
                    analysis={document.data?.analysis ?? null}
                    counts={countByType(allLinks)}
                    shown={shownLinks}
                    onToggle={(type) => setShownLinks((prev) => ({ ...prev, [type]: !prev[type] }))}
                  />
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
              onRepreview={(next) => {
                setPromptText(next);
                setPreviewOpen(true);
                preview.mutate({ prompt: next.trim() });
              }}
              documentId={documentId}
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

// Legend of the document-level annotation types, with the colour each has in the PENMAN view and
// on the graph. On the graph the labels are also the switches. The info button lists what the
// reader should know: it is a prediction, when it ran, and the validator's messages.
function LinkLegend({
  analysis,
  format,
  counts,
  shown,
  onToggle,
}: {
  analysis: StoredAnalysis;
  format: GraphFormat;
  counts: Record<LinkType, number>;
  shown: Record<LinkType, boolean>;
  onToggle: (type: LinkType) => void;
}) {
  const [infoOpen, setInfoOpen] = useState(false);
  // On the graph the switches stay folded until asked for; only the types found are listed.
  const [open, setOpen] = useState(false);
  const types = LINK_TYPES.filter(
    ({ type }) => counts[type] > 0 && (format === "graph" || type !== "relations"),
  );
  const alerts = analysis.problems.length;
  const total = types.reduce((n, { type }) => n + counts[type], 0);
  return (
    <div className="link-legend">
      {format === "graph" && (
        <button
          type="button"
          className="button small"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          title="Show or hide the document links"
        >
          Links <span className="doc-meta">{total}</span> {open ? "▴" : "▾"}
        </button>
      )}
      {(format !== "graph" || open) && (
        <div
          className="doc-links-switches"
          role="group"
          aria-label="Document-level annotation types"
        >
          {types.map(({ type, label }) =>
            format === "graph" ? (
              <label key={type} className={`link-switch link-switch-${type}`}>
                <input type="checkbox" checked={shown[type]} onChange={() => onToggle(type)} />
                {label} <span className="doc-meta">{counts[type]}</span>
              </label>
            ) : (
              <span key={type} className={`link-switch link-switch-${type}`}>
                {label} <span className="doc-meta">{counts[type]}</span>
              </span>
            ),
          )}
        </div>
      )}
      <button
        type="button"
        className="button small info-button"
        aria-expanded={infoOpen}
        aria-label="About the document-level annotation"
        onClick={() => setInfoOpen((v) => !v)}
      >
        ⓘ{alerts > 0 ? ` ${alerts}` : ""}
      </button>
      {infoOpen && (
        <div className="info-popover" role="note">
          <p>
            A prediction from the models, not checked by a person. Analysed{" "}
            {new Date(analysis.analyzedAt).toLocaleString()} in {Math.round(analysis.seconds)} s.
          </p>
          {format !== "graph" && (
            <p>
              Cause, condition and contrast links have no place in the UMR block; the graph view
              shows them.
            </p>
          )}
          {alerts > 0 ? (
            <>
              <p className="doc-meta">Validator messages:</p>
              <ul>
                {analysis.problems.map((p, i) => (
                  <li key={i}>{p}</li>
                ))}
              </ul>
            </>
          ) : (
            <p className="doc-meta">The validator found no problems.</p>
          )}
        </div>
      )}
    </div>
  );
}

// The graph of the whole document: every parsed sentence, connected in reading order.
function GraphPane({
  title,
  sentences,
  format,
  zoom,
  onZoom,
  fitKey,
  physics,
  resetKey,
  corner,
  parseError,
  links,
  analysis,
  counts,
  shown,
  onToggle,
}: {
  title: string;
  sentences: SentenceGraph[];
  format: GraphFormat;
  zoom: number;
  onZoom: (zoom: number) => void;
  fitKey: number;
  physics: boolean;
  resetKey: number;
  corner?: ReactNode;
  parseError: string | null;
  links: DocLink[];
  analysis: StoredAnalysis | null;
  counts: Record<LinkType, number>;
  shown: Record<LinkType, boolean>;
  onToggle: (type: LinkType) => void;
}) {
  const doc = useMemo(() => buildDocumentGraph(title, sentences), [title, sentences]);
  return (
    <>
      {parseError && <p className="error-text">{parseError}</p>}
      {analysis && format === "penman" && (
        <LinkLegend
          analysis={analysis}
          format={format}
          counts={counts}
          shown={shown}
          onToggle={onToggle}
        />
      )}
      {format === "graph" ? (
        sentences.length === 0 ? (
          <p className="graph-empty">No sentences yet. Write a sentence and it appears here.</p>
        ) : (
          <GraphView
            nodes={doc.nodes}
            edges={doc.edges}
            zoom={zoom}
            links={links}
            onFit={onZoom}
            onZoom={onZoom}
            fitKey={fitKey}
            physics={physics}
            resetKey={resetKey}
            corner={corner}
            overlay={
              analysis ? (
                <LinkLegend
                  analysis={analysis}
                  format={format}
                  counts={counts}
                  shown={shown}
                  onToggle={onToggle}
                />
              ) : undefined
            }
          />
        )
      ) : (
        <pre className="penman-block">
          {sentences.length ? (
            <UmrText text={documentPenman(sentences, analysis?.annotation)} />
          ) : (
            "No sentences yet."
          )}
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
function PromptBar({
  value,
  onChange,
  onSubmit,
  onPreview,
  previewing,
  previewResult,
  previewOpen,
  onClosePreview,
  onRepreview,
  documentId,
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
  onRepreview: (prompt: string) => void;
  documentId: string | null;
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
          Preview shows the editor's suggestion; you accept or reject each change before anything is
          applied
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
        <EditPreviewPanel
          result={previewResult}
          documentId={documentId}
          onClose={onClosePreview}
          onRepreview={onRepreview}
        />
      )}
      {documentId && <EditHistory documentId={documentId} />}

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
