import { useTrace } from "../lib/hooks";

// Debug mode: how the editor took its decisions in one parse run. Visible only
// with the editor.debug permission; the API enforces the same rule.
export function DebugPanel({
  documentId,
  runId,
  runs,
  onPickRun,
  showDebug,
  setShowDebug,
  canDebug,
}: {
  documentId: string;
  runId: string | null;
  runs: Array<{ id: string; adapter: string; startedAt: string }>;
  onPickRun: (runId: string | null) => void;
  showDebug: boolean;
  setShowDebug: (v: boolean) => void;
  canDebug: boolean;
}) {
  const trace = useTrace(documentId, runId);

  return (
    <div className="debug-panel">
      <div className="debug-header">
        <button className="debug-toggle" onClick={() => setShowDebug(!showDebug)}>
          {showDebug ? "▾" : "▸"} Debug: editor decisions
        </button>
      </div>
      {showDebug && (
        <div className="debug-body">
          {!canDebug && (
            <p className="doc-meta">No parse run in this session yet — press Analyze.</p>
          )}
          {runs.length > 0 && (
            <label className="debug-run-picker">
              Run:{" "}
              <select value={runId ?? ""} onChange={(e) => onPickRun(e.target.value || null)}>
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {new Date(r.startedAt).toLocaleTimeString()} · {r.adapter}
                  </option>
                ))}
              </select>
            </label>
          )}
          {trace.isError && <p className="error-text">Trace needs the editor.debug permission.</p>}
          {trace.data && (
            <ol className="trace-list">
              {trace.data.steps.map((step) => (
                <li key={step.step} className={`trace-step stage-${step.stage.toLowerCase()}`}>
                  <span className="trace-stage">{step.stage}</span>
                  <span className="trace-decision">{step.decision}</span>
                  {Object.keys(step.detail).length > 0 && (
                    <pre className="trace-detail">{JSON.stringify(step.detail, null, 2)}</pre>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  );
}
