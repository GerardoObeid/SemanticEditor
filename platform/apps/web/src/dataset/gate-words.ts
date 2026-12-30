// The gate answers with codes ("frame_unknown:show-77"); these are the words a reviewer reads.
// Unknown codes are shown as they are.
const WORDS: Record<string, (detail: string) => string> = {
  decode_error: () => "The graph does not read as PENMAN.",
  unbalanced_parentheses: () => "The parentheses do not match.",
  frame_unknown: (d) => `“${d}” is not a PropBank roleset we know.`,
  aspect_value: (d) =>
    `“${d}” is not an aspect value (state, habitual, activity, endeavor, performance, process).`,
  modal_value: (d) => `“${d}” is not a modal-strength value.`,
  loop: () => "The graph has a loop.",
};

export function gateWords(code: string): string {
  const at = code.indexOf(":");
  const name = at < 0 ? code : code.slice(0, at);
  const detail = at < 0 ? "" : code.slice(at + 1);
  return WORDS[name]?.(detail) ?? code;
}

// The distinct problems to show: the gate's own words first, then codes it did not already say.
export function gateLines(reason: string | null, issues: string[]): string[] {
  const text = (reason ?? "").toLowerCase();
  const rest = issues.filter((code) => !text.includes(code.toLowerCase()));
  return [...new Set(rest.map(gateWords))];
}
