import { Fragment, type MouseEvent, type ReactNode } from "react";
import type { GuidelineBlock, GuidelineSpan, Guidelines } from "@semproj/contracts";
import { useDatasetGuidelines } from "../lib/hooks";

// Our annotation guidelines, read from the bundle built from datasetGeneration/guidelines
// (platform/tools/build_guidelines_bundle.py). Every citation of the official UMR 0.9
// text opens that section in the appendix at the foot of the page.

const CHECK_MEANING: Record<string, string> = {
  V: "A program checks the graph alone",
  T: "A program checks the graph against the sentence text",
  E: "A deterministic engine produces the value",
  J: "A judge answers a closed question",
};

export function GuidelinesPage() {
  const query = useDatasetGuidelines();

  if (query.isLoading) return <p className="page-loading">Loading the guidelines…</p>;
  if (query.isError) {
    return (
      <div className="dataset guidelines">
        <h1>Annotation guidelines</h1>
        <p className="error-text">{(query.error as Error).message}</p>
      </div>
    );
  }
  if (!query.data) return null;
  return <GuidelinesView g={query.data} />;
}

function GuidelinesView({ g }: { g: Guidelines }) {
  const ruleCount = g.sections.reduce(
    (n, s) =>
      n +
      s.blocks.reduce(
        (m, b) => m + (b.type === "list" ? b.items.filter((i) => i.id).length : 0),
        0,
      ),
    0,
  );
  const departures = new Set<string>();
  for (const s of g.sections)
    for (const b of s.blocks)
      if (b.type === "table") for (const r of b.rows) if (r.anchor) departures.add(r.anchor);
  const citedCount = Object.keys(g.originals).length;

  return (
    <div className="dataset guidelines">
      <header className="dataset-head">
        <h1>Annotation guidelines</h1>
        <p className="lede">
          The rules for the sentence graph of an English sentence, and for the links between
          sentences. They build on the official UMR 0.9 guidelines. Where UMR is silent, ambiguous
          or cannot be checked by a program, we choose one reading and record it as a departure.
        </p>
        <p className="guide-version">{g.title}</p>
      </header>

      <div className="stat-row guide-facts">
        <div className="stat">
          <span className="stat-num">{ruleCount}</span>
          <span className="stat-label">rules with an id</span>
        </div>
        <div className="stat">
          <span className="stat-num">{departures.size}</span>
          <span className="stat-label">departures from UMR 0.9</span>
        </div>
        <div className="stat">
          <span className="stat-num">{citedCount}</span>
          <span className="stat-label">official sections cited</span>
        </div>
      </div>

      <section className="guide-checks" aria-labelledby="checks-title">
        <h2 id="checks-title">How a rule is checked</h2>
        <dl>
          {Object.entries(CHECK_MEANING).map(([code, meaning]) => (
            <div key={code} className="guide-check">
              <dt>
                <span className="check-tag">{code}</span>
              </dt>
              <dd>{meaning}</dd>
            </div>
          ))}
        </dl>
      </section>

      <div className="guide-body">
        <nav className="guide-contents" aria-label="Guidelines contents">
          <ol>
            {g.sections.map((s) => (
              <li key={s.id}>
                <a href={`#${s.id}`} onClick={(e) => jumpTo(e, s.id)}>
                  {s.title}
                </a>
              </li>
            ))}
            <li>
              <a href="#cited" onClick={(e) => jumpTo(e, "cited")}>
                Official sections cited
              </a>
            </li>
          </ol>
        </nav>

        <div className="guide-text">
          {g.sections.map((s) => (
            <section key={s.id} id={s.id} className="guide-section">
              <h2>{s.title}</h2>
              {s.blocks.map((b, i) => (
                <Fragment key={i}>{renderBlock(b, g.originals)}</Fragment>
              ))}
            </section>
          ))}

          <section id="cited" className="guide-section">
            <h2>Official sections cited</h2>
            <p>
              Each citation in the text, such as U 3-1-1, opens its section here. The excerpts are
              the official UMR 0.9 text, cut at about 3,000 characters; the full text is in the UMR
              0.9 file.
            </p>
            {Object.entries(g.originals).map(([num, o]) => (
              <details key={num} id={`umr-${num}`} className="official">
                <summary>
                  <span className="official-id">U {num}</span>
                  {o.title || "Not found in the UMR 0.9 file"}
                </summary>
                <pre className="official-text">
                  {o.text || "No text for this section in the UMR 0.9 file."}
                </pre>
              </details>
            ))}
          </section>
        </div>
      </div>
    </div>
  );
}

function renderBlock(block: GuidelineBlock, originals: Guidelines["originals"]): ReactNode {
  switch (block.type) {
    case "p":
      return <p>{renderSpans(block.spans, originals)}</p>;
    case "h3":
      return <h3>{block.title}</h3>;
    case "list": {
      if (block.items.every((it) => it.id)) {
        return (
          <div className="rule-list">
            {block.items.map((it, i) => (
              <div key={i} className="rule" id={`rule-${it.id}`}>
                <span className="rule-id">{it.id}</span>
                <p className="rule-text">{renderSpans(it.spans, originals)}</p>
                <span className="rule-checks">
                  {it.checks.map((c) => (
                    <abbr key={c} className="check-tag" title={CHECK_MEANING[c] ?? c}>
                      {c}
                    </abbr>
                  ))}
                </span>
              </div>
            ))}
          </div>
        );
      }
      return (
        <ul className="guide-bullets">
          {block.items.map((it, i) => (
            <li key={i}>{renderSpans(it.spans, originals)}</li>
          ))}
        </ul>
      );
    }
    case "table":
      return (
        <div className="table-wrap">
          <table className="modes-table guide-table">
            <thead>
              <tr>
                {block.head.map((h, i) => (
                  <th key={i} scope="col">
                    {renderSpans(h, originals)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((r, i) => (
                <tr key={i} id={r.anchor ? r.anchor.toLowerCase() : undefined}>
                  {r.cells.map((c, j) => (
                    <td key={j}>{renderSpans(c, originals)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
  }
}

function renderSpans(spans: GuidelineSpan[], originals: Guidelines["originals"]): ReactNode[] {
  return spans.map((s, i) => <Fragment key={i}>{renderSpan(s, originals)}</Fragment>);
}

function renderSpan(s: GuidelineSpan, originals: Guidelines["originals"]): ReactNode {
  switch (s.t) {
    case "text":
      return s.v;
    case "b":
      return <strong>{s.v}</strong>;
    case "code":
      return <code>{s.v}</code>;
    case "ref":
      if (s.k === "umr" && s.id) {
        const title = originals[s.id]?.title;
        return (
          <a
            className="cite"
            href={`#umr-${s.id}`}
            title={title ? `UMR 0.9: ${title}` : "UMR 0.9"}
            onClick={(e) => jumpTo(e, `umr-${s.id}`)}
          >
            {s.label}
          </a>
        );
      }
      if (s.k === "dep" && s.id) {
        const target = s.id.toLowerCase();
        return (
          <a className="cite" href={`#${target}`} onClick={(e) => jumpTo(e, target)}>
            {s.label}
          </a>
        );
      }
      return (
        <span className="cite cite-plus" title={s.note ?? "UMR, with a clarification of ours"}>
          {s.label}
        </span>
      );
  }
}

// In-page link: scroll to the target and open it when it is a disclosure (an official section).
function jumpTo(event: MouseEvent<HTMLAnchorElement>, id: string) {
  const target = document.getElementById(id);
  event.preventDefault();
  if (!target) return;
  if (target instanceof HTMLDetailsElement) target.open = true;
  target.scrollIntoView({ behavior: "smooth", block: "start" });
}
