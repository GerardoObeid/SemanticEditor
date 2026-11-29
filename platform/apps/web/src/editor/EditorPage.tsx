import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import type { Profile } from "@semproj/contracts";
import {
  useCreateDocument,
  useCreatePrompt,
  useDocuments,
  useDocument,
  useParseDocument,
  usePrompts,
  useUpdateDocument,
  useRuns,
  useTrace,
  getLastRunId,
  setLastRunId,
} from "../lib/hooks";
import { DEFAULT_ZOOM, GraphView, ZoomControls } from "../graph/GraphView";
import { buildDocumentGraph, documentPenman } from "../graph/document-graph";
import { formatPenman } from "../graph/format-penman";
import type { SentenceGraph } from "@semproj/contracts";

// Autosave delay after the last keystroke, in milliseconds.
const AUTOSAVE_MS = 1000;

// Graph pane: one sentence or the whole document; drawn as a graph or as PENMAN.
type GraphScope = "sentence" | "document";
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
  const [selectedSentence, setSelectedSentence] = useState<number>(0);
  const [dirty, setDirty] = useState(false);
  // Debug panel starts collapsed so the graph gets the vertical space; open it from its header.
  const [showDebug, setShowDebug] = useState(false);
  const [graphScope, setGraphScope] = useState<GraphScope>("sentence");
  const [graphFormat, setGraphFormat] = useState<GraphFormat>("graph");
  const [graphZoom, setGraphZoom] = useState<number>(DEFAULT_ZOOM);
  const [view, setView] = useState<ViewMode>("split");
  const [promptText, setPromptText] = useState("");
  const [docMenuOpen, setDocMenuOpen] = useState(false);

  // Load text into the form when the document changes (not on every refetch).
  useEffect(() => {
    if (document.data) {
      setText(document.data.text);
      setTitle(document.data.title);
      setDirty(false);
      setSelectedSentence(0);
    }
  }, [document.data?.id]);

  const create = useCreateDocument();
  const update = useUpdateDocument(documentId);
  const parse = useParseDocument(documentId);
  const prompts = usePrompts(documentId);
  const sendPrompt = useCreatePrompt(documentId);

  const sentences = document.data?.sentences ?? [];
  const selected = useMemo(
    () => sentences.find((s) => s.sentenceIndex === selectedSentence) ?? sentences[0],
    [sentences, selectedSentence],
  );
  const canDebug = documentId !== null && getLastRunId(documentId) !== null;

  const newDocument = (source: "pasted" | "written") => {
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
        onSuccess: () => {
          // Only clear the flag if nothing changed while the save was in flight.
          const now = latest.current;
          if (now.text === sent.text && (now.title || "Untitled") === sent.title) setDirty(false);
          parse.mutate({}, { onSuccess: ({ runId }) => setLastRunId(documentId, runId) });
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
      : parse.isPending
        ? "Analyzing…"
        : parse.isError
          ? "Analysis failed"
          : "Saved";

  const submitPrompt = () => {
    const value = promptText.trim();
    if (!value) return;
    setPromptText("");
    sendPrompt.mutate(value);
  };

  // Sentence chips: shown right above the graph they select (and under the text in text view).
  const sentenceStrip = (
    <div className="sentence-strip">
      {sentences.map((s) => (
        <button
          key={s.sentenceId}
          className={`sentence-chip status-${s.status} ${s.sentenceIndex === (selected?.sentenceIndex ?? -1) ? "active" : ""}`}
          onClick={() => setSelectedSentence(s.sentenceIndex)}
          title={s.sentenceText}
        >
          {s.sentenceIndex + 1}
          <span className={`status-dot ${s.status}`} />
        </button>
      ))}
      {sentences.length === 0 && <span className="doc-meta">No sentences yet.</span>}
    </div>
  );

  return (
    <div className="editor editor-v2">
      <div className="editor-main">
        {documentId === null ? (
          <div className="editor-empty">
            <h2>No document open</h2>
            <p>Create a document or paste text to start.</p>
            <div className="editor-empty-actions">
              <button className="button primary" onClick={() => newDocument("written")} disabled={create.isPending}>
                New document
              </button>
              <button className="button" onClick={() => newDocument("pasted")} disabled={create.isPending}>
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
                  <span className="doc-menu-caret" aria-hidden>▾</span>
                </button>
                {docMenuOpen && (
                  <>
                    <div className="doc-menu-backdrop" onClick={() => setDocMenuOpen(false)} />
                    <div className="doc-menu-panel">
                      <div className="rail-actions">
                        <button className="button small" onClick={() => { setDocMenuOpen(false); newDocument("written"); }}>New</button>
                        <button className="button small" onClick={() => { setDocMenuOpen(false); newDocument("pasted"); }}>Paste text</button>
                      </div>
                      <ul className="doc-list">
                        {(documents.data ?? []).map((doc) => (
                          <li key={doc.id}>
                            <button
                              className={doc.id === documentId ? "doc-item active" : "doc-item"}
                              onClick={() => {
                                setDocMenuOpen(false);
                                if (doc.id !== documentId) navigate(`/editor/${doc.id}`);
                              }}
                            >
                              {doc.title}
                              <span className="doc-meta">{doc.sentenceCount} sentences</span>
                            </button>
                          </li>
                        ))}
                        {documents.data?.length === 0 && <li className="doc-meta">No documents yet.</li>}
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
                title={parse.isError ? (parse.error as Error).message : undefined}
                aria-live="polite"
              >
                {saveStatus}
              </span>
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
                  <div className="pane-bar">
                    {sentenceStrip}
                    <div className="pane-toggles">
                      <Segmented<GraphScope>
                        label="Graph scope"
                        value={graphScope}
                        onChange={setGraphScope}
                        options={[
                          { value: "sentence", label: "Sentence" },
                          { value: "document", label: "Document" },
                        ]}
                      />
                      <Segmented<GraphFormat>
                        label="Graph format"
                        value={graphFormat}
                        onChange={setGraphFormat}
                        options={[
                          { value: "graph", label: "Graph" },
                          { value: "penman", label: "PENMAN" },
                        ]}
                      />
                    </div>
                    {graphFormat === "graph" && <ZoomControls zoom={graphZoom} onChange={setGraphZoom} />}
                  </div>
                  <GraphPane
                    title={title}
                    sentences={sentences}
                    selected={selected}
                    scope={graphScope}
                    format={graphFormat}
                    zoom={graphZoom}
                    parseError={parse.isError ? (parse.error as Error).message : null}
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

            {view === "text" && sentenceStrip}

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

function GraphPane({
  title,
  sentences,
  selected,
  scope,
  format,
  zoom,
  parseError,
}: {
  title: string;
  sentences: SentenceGraph[];
  selected?: SentenceGraph;
  scope: GraphScope;
  format: GraphFormat;
  zoom: number;
  parseError: string | null;
}) {
  if (scope === "document") {
    const doc = buildDocumentGraph(title, sentences);
    const parsed = sentences.filter((s) => s.status === "parsed").length;
    return (
      <>
        <div className="graph-header">
          <span className="graph-sentence">
            Whole document · {sentences.length} sentences connected in reading order
          </span>
          <span className="status-badge">{parsed}/{sentences.length} parsed</span>
        </div>
        {parseError && <p className="error-text">{parseError}</p>}
        {format === "graph" ? (
          sentences.length === 0 ? (
            <p className="graph-empty">No sentences yet.</p>
          ) : (
            <GraphView nodes={doc.nodes} edges={doc.edges} zoom={zoom} />
          )
        ) : (
          <pre className="penman-block">{sentences.length ? documentPenman(sentences) : "No sentences yet."}</pre>
        )}
      </>
    );
  }

  if (!selected) {
    return (
      <>
        <div className="editor-placeholder">
          <p>The graph appears here as you write and analyze.</p>
        </div>
      </>
    );
  }
  return (
    <>
      <div className="graph-header">
        <span className="graph-sentence">{selected.sentenceText}</span>
        <span className={`status-badge ${selected.status}`}>
          {selected.status}
          {selected.parser ? ` · ${selected.parser}` : ""}
        </span>
      </div>
      {(parseError || selected.error) && <p className="error-text">{parseError ?? selected.error}</p>}
      {format === "graph" ? (
        <GraphView nodes={selected.nodes} edges={selected.edges} zoom={zoom} />
      ) : (
        <pre className="penman-block">{selected.penman ? formatPenman(selected.penman) : "No PENMAN yet — press Analyze."}</pre>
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
        <span className="prompt-sub">prompts are registered — the editing pipeline is not connected yet</span>
      </div>

      {thread.length > 0 && (
        <ul className="prompt-thread">
          {thread.map((p) => (
            <li key={p.id} className="prompt-msg">
              <div className="bubble bubble-user">{p.text}</div>
              <div className="bubble bubble-bot">
                <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                  <path d="M4 12.5 9.5 18 20 6.5" />
                </svg>
                <span>Received{p.status === "received" ? " — queued for the editing pipeline" : ""}</span>
                <span className="prompt-time">
                  {new Date(p.createdAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="prompt-row">
        <span className="prompt-input-icon" aria-hidden>
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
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
        <button className="button primary send-btn" onClick={onSubmit} disabled={pending || !value.trim()}>
          Send
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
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
