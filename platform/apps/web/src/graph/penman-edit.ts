// Small, careful edits of a sentence graph written in PENMAN. They change one thing and leave every
// variable as it is, so the document-level links that name the nodes keep working.

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

// The variables a graph declares: "(s1h / hunt-01" declares s1h.
export function variablesOf(penman: string): string[] {
  return [...penman.matchAll(/\(\s*([^\s()]+)\s*\//g)].map((m) => m[1]!);
}

// The node `variable` gets another concept (a new frame, for example).
export function setConcept(penman: string, variable: string, concept: string): string | null {
  const pattern = new RegExp(`(\\(\\s*${escape(variable)}\\s*/\\s*)([^\\s()]+)`);
  return pattern.test(penman) ? penman.replace(pattern, `$1${concept}`) : null;
}

// The relation from `parent` to `child` with the role `from` gets the role `to`. The graph is read
// token by token, so only the relation that really leaves `parent` is changed: a node that hangs from
// the same role of several parents (a shared ARG0) is not confused with another edge. Returns null,
// and changes nothing, if that relation cannot be found exactly once.
export function setRole(
  penman: string,
  parent: string,
  child: string,
  from: string,
  to: string,
): string | null {
  const wanted = `:${from.replace(/^:/, "")}`;
  const label = `:${to.replace(/^:/, "")}`;
  const tokens = [...penman.matchAll(/\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+/g)].map((m) => ({
    text: m[0],
    at: m.index ?? 0,
  }));
  const stack: string[] = [];
  const hits: Array<{ at: number; length: number }> = [];
  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i]!;
    if (t.text === "(") {
      stack.push(tokens[i + 1]?.text ?? "");
    } else if (t.text === ")") {
      stack.pop();
    } else if (t.text === wanted && stack[stack.length - 1] === parent) {
      const next = tokens[i + 1]?.text;
      const target = next === "(" ? tokens[i + 2]?.text : next;
      if (target === child) hits.push({ at: t.at, length: t.text.length });
    }
  }
  if (hits.length !== 1) return null;
  const hit = hits[0]!;
  return penman.slice(0, hit.at) + label + penman.slice(hit.at + hit.length);
}
