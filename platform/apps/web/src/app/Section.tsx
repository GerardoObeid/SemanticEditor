import type { ReactNode } from "react";

// A part of a page: the title and an optional note on the left, the content on the right.
// Every page uses it, so the same structure reads the same on each tab.
export function Section({
  id,
  title,
  note,
  children,
}: {
  id: string;
  title: string;
  note?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="section" aria-labelledby={`${id}-title`}>
      <div className="section-head">
        <h2 id={`${id}-title`}>{title}</h2>
        {note && <p>{note}</p>}
      </div>
      <div className="section-body">{children}</div>
    </section>
  );
}
