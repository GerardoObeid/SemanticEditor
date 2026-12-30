import { useMemo } from "react";

// Where each token of an alignment sits in the text: [start, end) offsets, found by reading the text
// from left to right. Null when a token cannot be found (then nothing is highlighted).
export function tokenOffsets(text: string, tokens: string[]): Array<[number, number]> | null {
  const spans: Array<[number, number]> = [];
  let from = 0;
  for (const token of tokens) {
    const at = text.indexOf(token, from);
    if (at < 0) return null;
    spans.push([at, at + token.length]);
    from = at + token.length;
  }
  return spans;
}

// The sentence, with the words from token `start` to token `end` (1-based, inclusive) marked.
export function HighlightedText({
  text,
  tokens,
  start,
  end,
}: {
  text: string;
  tokens: string[] | null | undefined;
  start?: number;
  end?: number;
}) {
  const spans = useMemo(() => (tokens ? tokenOffsets(text, tokens) : null), [text, tokens]);
  const first = spans && start && start > 0 ? spans[start - 1] : undefined;
  const last = spans && end && end > 0 ? spans[end - 1] : undefined;
  if (!first || !last) return <p className="sentence-line">{text}</p>;
  return (
    <p className="sentence-line">
      {text.slice(0, first[0])}
      <mark className="aligned-words">{text.slice(first[0], last[1])}</mark>
      {text.slice(last[1])}
    </p>
  );
}
