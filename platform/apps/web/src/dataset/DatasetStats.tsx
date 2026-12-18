import type { DatasetSetFigures, DatasetStats } from "@semproj/contracts";

// Figures of the two sets, counted by the bundle builder from the files. The model output is
// never reviewed; every place that names it says so. Layout: a ledger of the figures on the left,
// the sentences of each source group on the right (the figure the team reads first), then how the
// document-level links split by type and which gate issues are most frequent.

export const SET_LABEL = {
  reviewed: "Reviewed",
  model: "Model output, not reviewed",
} as const;

const LINKS: Array<[string, string]> = [
  ["temporal", "Temporal"],
  ["modal", "Modal"],
  ["coref", "Coreference"],
  ["same_event", "Same event"],
  ["relations", "Relations"],
];

const n = (value: number) => value.toLocaleString("en-US");
const pct = (part: number, whole: number) =>
  whole === 0 ? "–" : `${((100 * part) / whole).toFixed(1)}%`;
const sum = (a: Record<string, number>) => Object.values(a).reduce((x, y) => x + y, 0);

type Line = { label: string; cells: [string, string, string]; sub?: boolean };
type Block = { title: string; lines: Line[] };

function blocks(r: DatasetSetFigures, m: DatasetSetFigures): Block[] {
  const three = (f: (x: DatasetSetFigures) => number): [string, string, string] => [
    n(f(r)),
    n(f(m)),
    n(f(r) + f(m)),
  ];
  const aligned = (a: number, t: number) => `${n(a)} · ${pct(a, t)}`;
  return [
    {
      title: "Size",
      lines: [
        { label: "Documents", cells: three((x) => x.documents) },
        { label: "Sentences", cells: three((x) => x.sentences) },
        { label: "Valid sentence graphs", cells: three((x) => x.validGraphs) },
        { label: "Nodes", cells: three((x) => x.nodes) },
        {
          label: "Nodes aligned to words",
          cells: [
            aligned(r.alignedNodes, r.nodes),
            aligned(m.alignedNodes, m.nodes),
            aligned(r.alignedNodes + m.alignedNodes, r.nodes + m.nodes),
          ],
        },
      ],
    },
    {
      title: "Document-level links",
      lines: [
        { label: "All links", cells: three((x) => sum(x.links)) },
        ...LINKS.map(([key, label]): Line => ({
          label,
          cells: three((x) => x.links[key] ?? 0),
          sub: true,
        })),
      ],
    },
    {
      title: "Checks",
      lines: [
        {
          label: "Sentences with gate issues",
          cells: ["not recorded", aligned(m.sentencesWithIssues ?? 0, m.sentences), "–"],
        },
        {
          label: "Sentences without a valid graph",
          cells: ["0", n(m.sentences - m.validGraphs), n(m.sentences - m.validGraphs)],
        },
        {
          label: "Parsed by the fallback decoder",
          cells: ["–", n(m.fallbackDecoder ?? 0), "–"],
        },
        {
          label: "Documents with validator notes",
          cells: ["–", n(m.documentsWithProblems ?? 0), "–"],
        },
      ],
    },
  ];
}

function Ledger({ r, m }: { r: DatasetSetFigures; m: DatasetSetFigures }) {
  return (
    <table className="ledger">
      <thead>
        <tr>
          <th scope="col">
            <span className="visually-hidden">Figure</span>
          </th>
          <th scope="col">
            <span className="set-badge set-badge-reviewed">{SET_LABEL.reviewed}</span>
          </th>
          <th scope="col">
            <span className="set-badge set-badge-model">{SET_LABEL.model}</span>
          </th>
          <th scope="col">Total</th>
        </tr>
      </thead>
      {blocks(r, m).map((block) => (
        <tbody key={block.title}>
          <tr className="ledger-title">
            <th colSpan={4} scope="colgroup">
              {block.title}
            </th>
          </tr>
          {block.lines.map((line) => (
            <tr key={line.label} className={line.sub ? "sub" : undefined}>
              <th scope="row">{line.label}</th>
              {line.cells.map((c, i) => (
                <td key={i} className={c === "–" || c === "not recorded" ? "none" : undefined}>
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  );
}

// Sentences per source group: each bar is the group's total, split into reviewed and model output.
function Sources({ r, m }: { r: DatasetSetFigures; m: DatasetSetFigures }) {
  const names = [...new Set([...Object.keys(r.groupSentences), ...Object.keys(m.groupSentences)])];
  const total = (g: string) => (r.groupSentences[g] ?? 0) + (m.groupSentences[g] ?? 0);
  names.sort((a, b) => total(b) - total(a));
  const max = Math.max(1, ...names.map(total));
  const all = r.sentences + m.sentences;
  return (
    <div className="sources">
      <h3>Sentences per source</h3>
      <table className="sources-table">
        <thead>
          <tr>
            <th scope="col">Source</th>
            <th scope="col">Docs</th>
            <th scope="col">Reviewed</th>
            <th scope="col">Model</th>
            <th scope="col">Sentences</th>
          </tr>
        </thead>
        <tbody>
          {names.map((g) => {
            const rs = r.groupSentences[g] ?? 0;
            const ms = m.groupSentences[g] ?? 0;
            return (
              <tr key={g}>
                <th scope="row">{g}</th>
                <td>{n((r.groups[g] ?? 0) + (m.groups[g] ?? 0))}</td>
                <td>{n(rs)}</td>
                <td>{n(ms)}</td>
                <td className="sources-bar-cell">
                  <span className="sources-total">{n(total(g))}</span>
                  <span className="sources-bar" style={{ width: `${(100 * total(g)) / max}%` }}>
                    <span className="seg seg-reviewed" style={{ flexGrow: rs }} />
                    <span className="seg seg-model" style={{ flexGrow: ms }} />
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">All sources</th>
            <td>{n(r.documents + m.documents)}</td>
            <td>{n(r.sentences)}</td>
            <td>{n(m.sentences)}</td>
            <td>
              <span className="sources-total">{n(all)}</span>
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

// Each set's links as one bar split by type, in the colours the PENMAN view uses.
function LinkMix({ r, m }: { r: DatasetSetFigures; m: DatasetSetFigures }) {
  const row = (x: DatasetSetFigures, tone: "reviewed" | "model") => {
    const total = sum(x.links);
    return (
      <div className="mix-row">
        <span className={`set-badge set-badge-${tone}`}>{SET_LABEL[tone]}</span>
        <span className="mix-bar" role="img" aria-label={`Links by type, ${SET_LABEL[tone]}`}>
          {LINKS.map(([k, label]) => (
            <span
              key={k}
              className={`mix-seg mix-${k}`}
              style={{ flexGrow: x.links[k] ?? 0 }}
              title={`${label}: ${n(x.links[k] ?? 0)} (${pct(x.links[k] ?? 0, total)})`}
            />
          ))}
        </span>
      </div>
    );
  };
  return (
    <div className="mix">
      <h3>Document-level links by type</h3>
      {row(r, "reviewed")}
      {row(m, "model")}
      <ul className="mix-key">
        {LINKS.map(([k, label]) => (
          <li key={k}>
            <span className={`mix-dot mix-${k}`} aria-hidden />
            {label}{" "}
            <span className="doc-meta">
              {pct(r.links[k] ?? 0, sum(r.links))} / {pct(m.links[k] ?? 0, sum(m.links))}
            </span>
          </li>
        ))}
      </ul>
      <p className="note">Share of each set's links: reviewed / model output.</p>
    </div>
  );
}

function Issues({ m }: { m: DatasetSetFigures }) {
  const items = Object.entries(m.issueTypes ?? {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);
  const max = Math.max(1, ...items.map(([, v]) => v));
  return (
    <div className="issues">
      <h3>Most frequent gate issues, model output</h3>
      <ol>
        {items.map(([k, v]) => (
          <li key={k}>
            <span className="issues-name">{k}</span>
            <span className="issues-bar" style={{ width: `${(100 * v) / max}%` }} />
            <span className="issues-count">{n(v)}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function DatasetStatistics({ stats }: { stats: DatasetStats }) {
  const r = stats.reviewed;
  const m = stats.model;
  return (
    <details className="dataset-stats fold" open>
      <summary id="stats-title">
        <h2>Statistics</h2>
      </summary>
      <div className="stats-top">
        <Ledger r={r} m={m} />
        <Sources r={r} m={m} />
      </div>
      <div className="stats-bottom">
        <LinkMix r={r} m={m} />
        <Issues m={m} />
      </div>
    </details>
  );
}
