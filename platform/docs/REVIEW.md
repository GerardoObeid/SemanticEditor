# Review comments

People comment on dataset sentences in the platform. A comment never edits the dataset: it is kept
with the author's name, an administrator accepts or rejects it, and the accepted ones leave as a
jsonl batch that the dataset team reads. This page says how it works and how to run it.

## Who can do what

| permission     | can                                                                                |
| -------------- | ---------------------------------------------------------------------------------- |
| `review`       | comment on any sentence of the Dataset tab; see and delete their own open comments |
| `review.admin` | see every comment, accept or reject it, export the accepted ones                   |

`review` can be requested in the app (account page) and approved in People & access.
`review.admin` is granted by an operator only: `pnpm --filter @semproj/api user:grant <email> review.admin`.
Commenting also needs `developer` to open the Dataset tab.

## What a comment holds

One comment is one record of the table `review_comments` (migration `0006`):

- who and when (`user_id`, `created_at`),
- which sentence: `dataset_version` (`v3/reviewed`, `v3/expansion` or `v2`), `set` (`reviewed` or
  `model_output`), `doc_id`, `sentence_id` (`d0007-s001`, the `sent_id` or `uid` of the dataset),
- the sentence text, and the md5 of the graph that was shown (`graph_md5`). A document id or a graph
  may change later, so these two let the dataset team see what the person actually looked at,
- `errors`: the marks. Each has a `kind`, a `severity` (major or minor), an optional guideline id
  (`rule`, e.g. C11), a short note, and optionally where it applies (`target`: node variable, concept
  and word span, never the variable alone, because revisions can rename variables). A `sense` mark can
  carry `suggestedFrame` (e.g. `check-08`),
- `comment` (free text), `proposed_graph` (a whole corrected PENMAN, optional),
- the decision: `status` (`open`, `accepted`, `rejected`, `applied`), who decided, when, and a note.

The kinds are the ten of the blind judge (sense, role, noncore, missing, extra, structure,
aspect_modal, neg_num_date, entity, other) plus `alignment`, `doc_coref` and `text`. The list lives in
`packages/contracts/src/index.ts` (`REVIEW_ERROR_KINDS`): change it there, and both the form and the
API follow.

A proposed graph is only checked for plausible PENMAN (balanced parentheses, a first node) when it is
saved. The real gate (structure, loops, PropBank inventory) runs on the dataset side before anything
is integrated.

## Screens

- **Dataset → a sentence → "Comments on this sentence"** (needs `review`): tick what is wrong, set the
  severity, the node, the guideline, write a comment, optionally paste a corrected graph.
- **Review** (sidebar): "My comments" for a reviewer, "All comments" for the administrator, who accepts
  or rejects each open comment with an optional note and presses "Export accepted comments".
- **PropBank frames** (node detail panel, editor and dataset): rolesets of the node's lemma, a search by
  meaning, and the roles of each. It helps to check a sense before marking it.

## Export

"Export accepted comments" takes every accepted comment that has not gone out yet, writes one jsonl
batch (one line per comment) and marks them with the batch name. A second press finds nothing new.
Files are never overwritten.

- Where: `REVIEW_EXPORT_DIR`. In development the default is `dataset/data/v3/review/incoming/`
  (the folder the dataset team reads). In production it is unset: nothing is written to the server's
  disk and the page offers the batch as a download.
- Name: `<YYYYMMDD>_<HHMMSS>.jsonl`.
- Line format (snake_case; fields with no value are left out):

```json
{
  "id": "…",
  "user": "person@example.org",
  "created_at": "2026-12-14T23:18:51Z",
  "dataset_version": "v3/reviewed",
  "set": "reviewed",
  "doc_id": "d0017",
  "sentence_id": "d0017-s001",
  "text": "…",
  "graph_md5": "…",
  "targets": [{ "type": "node", "var": "s1h", "concept": "hunt-01", "tokens": [14, 14] }],
  "errors": [
    {
      "kind": "sense",
      "severity": "major",
      "rule": "C11",
      "what": "…",
      "suggested_frame": "check-08",
      "target": { "type": "node", "var": "s1h" }
    }
  ],
  "comment": "…",
  "proposed_graph": "(s1 / …)",
  "status": "accepted",
  "admin": { "user": "admin@example.org", "decided_at": "…", "note": "…" }
}
```

What happens next is the dataset team's: they read `incoming/`, run each `proposed_graph` through their
gate, and move what they integrated to `processed/`. The platform does not write there.

## API

All under `/api/review`, behind the session, CSRF and permission guards.

| method and path                     | permission     | what                                     |
| ----------------------------------- | -------------- | ---------------------------------------- |
| `POST /comments`                    | `review`       | create a comment                         |
| `GET /comments?sentenceId=`         | `review`       | own comments, optionally one sentence    |
| `DELETE /comments/:id`              | `review`       | delete an own comment that is still open |
| `GET /admin/comments?status=`       | `review.admin` | every comment, optionally by status      |
| `POST /admin/comments/:id/decision` | `review.admin` | `{decision: "accept"                     | "reject", note?}` |
| `POST /admin/export`                | `review.admin` | export the accepted ones                 |

A comment that already went out in a batch cannot be decided again.

## Not built yet

- Marking a comment `applied` (the dataset team does it by hand for now).
- Editing a comment (delete and write a new one).
- Notifications, and a limit on comments per person.
- Real PENMAN parsing of the proposed graph on save (use the dataset gate).
