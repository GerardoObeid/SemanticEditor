import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import type { Profile } from "@semproj/contracts";
import {
  useCreateDocument,
  useCreatePrompt,
  useDocuments,
  useDocument,
  useAnalyzeDocument,
  usePrompts,
  useUpdateDocument,
  useRuns,
  useTrace,
  getLastRunId,
  setLastRunId,
} from "../lib/hooks";
import { DEFAULT_ZOOM, GraphView, ZoomControls } from "../graph/GraphView";
import { buildDocumentGraph, documentPenman } from "../graph/document-graph";
import type { SentenceGraph, StoredAnalysis } from "@semproj/contracts";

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
  const prompts = usePrompts(documentId);
  const sendPrompt = useCreatePrompt(documentId);

  const sentences = document.data?.sentences ?? [];
  const canDebug = documentId !== null && getLastRunId(documentId) !== null;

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
                  {document.data?.analysis && <DocumentLinks analysis={document.data.analysis} />}
                  <GraphPane
                    title={title}
                    sentences={sentences}
                    format={graphFormat}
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
function DocumentLinks({ analysis }: { analysis: StoredAnalysis }) {
  const a = analysis.annotation;
  const count =
    a.temporal.length + a.modal.length + a.coref.length + a.sameEvent.length + a.relations.length;
  return (
    <details className="doc-links">
      <summary>
        Document-level links: {count}
        <span className="doc-meta">
          {" "}
          prediction from models trained on silver labels · analysed{" "}
          {new Date(analysis.analyzedAt).toLocaleString()} in {Math.round(analysis.seconds)} s
        </span>
      </summary>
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
}: {
  title: string;
  sentences: SentenceGraph[];
  format: GraphFormat;
  zoom: number;
  parseError: string | null;
}) {
  const doc = useMemo(() => buildDocumentGraph(title, sentences), [title, sentences]);
  return (
    <>
      {parseError && <p className="error-text">{parseError}</p>}
      {format === "graph" ? (
        sentences.length === 0 ? (
          <p className="graph-empty">No sentences yet. Write a sentence and it appears here.</p>
        ) : (
          <GraphView nodes={doc.nodes} edges={doc.edges} zoom={zoom} />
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
function PromptBar({
  value,
  onChange,
  onSubmit,
  prompts,
  pending,
  error,
}: {
  value: string;
  onChange: (v: string) => void;
  onSubmit: () => void;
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
          prompts are registered — the editing pipeline is not connected yet
        </span>
      </div>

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
