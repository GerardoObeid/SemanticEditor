// The UMR text with the document-level lines in the colour of their type, and comments muted.
export function UmrText({ text }: { text: string }) {
  let kind: string | null = null;
  let inDoc = false;
  return (
    <>
      {text.split("\n").map((line, i) => {
        let cls: string | undefined;
        if (line.startsWith("# ")) {
          inDoc = line.startsWith("# document level");
          kind = null;
          cls = "umr-comment";
        } else if (inDoc) {
          const head = /^\s+:(temporal|modal|coref)\b/.exec(line);
          if (head) kind = head[1]!;
          if (line.includes(":same-event")) cls = "umr-sameEvent";
          else if (kind) cls = `umr-${kind}`;
        }
        return (
          <span key={i} className={cls}>
            {line}
            {"\n"}
          </span>
        );
      })}
    </>
  );
}
