# Modes plan: writer, writer with graph, developer

Status: **plan only, nothing of this is built yet** (except the landing text that describes it,
and the per-sentence regeneration described in section 6). Written 2026-12-06.

## 1. Goal

Three ways into the platform, one per kind of user:

| mode | who | sees | can do |
|---|---|---|---|
| **Writer** (standard) | people who write and edit text | the text only: no graph, no PENMAN, no alignments, no debug | write, paste, autosave |
| **Writer with graph** | people who want to see the structure of what they write | today's editor: text, sentence strip, graph, PENMAN, and the debug panel if they also have `editor.debug` | everything the writer can, plus inspecting the graphs |
| **Developer** | the team (and later outside collaborators) building the dataset | our documents by stage (`dataset/`): text, graphs, alignments, document-level annotation | annotate: give feedback, edit a sentence graph, fix alignments, add document-level links |

The developer annotations are the training signal for the next parser. The goal is a shared,
collaborative effort on the dataset, not only an internal tool.

## 2. Permissions (deny by default, as today)

Permissions are rows in `user_permissions`. Today: `editor`, `editor.debug`, `users.manage`.

| new permission | meaning |
|---|---|
| `editor` (exists) | can create and edit their own documents |
| `editor.graph` (new) | can receive graphs and the PENMAN through the API |
| `developer` (new) | can open dataset documents and annotate them |

- Writer = `editor`. Writer with graph = `editor` + `editor.graph`. Developer = `developer`
  (plus `editor.graph` implied, so graphs are readable in the developer view).
- Migration: every current `editor` user gets `editor.graph`, so nothing they see today disappears.
- Only `users.manage` grants these, in People & access (existing screen).

## 3. The hiding must be on the server

A UI that hides the graph is not enough: the API response would still carry it. So:

- `GET /api/editor/documents/:id` returns sentences **without** `nodes`, `edges`, `penman`, `align`
  unless the caller has `editor.graph`. Status (parsed / failed) can stay: it is not structure.
- The graph endpoints (trace, runs, prompts that show graphs) follow the same rule.
- Parsing still runs on save (see the open decision in section 8): the graph is stored, never sent.
- Tests for this must check the JSON of the response, not the rendered page.

## 4. Data model (one new migration, no changes to existing rows)

- `documents.source`: add `dataset` (read-only for everyone, owned by no user). `documents.dataset_stage`
  (text): `frozen_40`, `current`, `revision`, `new_docs`, and so on, from `datasetGeneration/data/`.
- `annotations`: `id`, `sentence_id`, `author_id`, `kind` (`feedback` | `graph_edit` | `alignment` |
  `doc_link`), `payload` (jsonb), `status` (`open` | `accepted` | `rejected`), `created_at`.
  Feedback is free text; the other kinds carry the change.
- `graph_versions`: every accepted graph edit keeps the previous PENMAN, so an edit can be undone
  and training data can be exported from a known version.
- Developer edits go to the sentence's current graph only after the structure check passes
  (`validate-graph.ts` in the platform; `datasetGeneration/code/gate/check.py` at export time).

## 5. Developer view (what it shows and does)

- Left: the document list grouped by stage (`dataset/current`, `dataset/revision`, `dataset/new_docs`).
  Filter by reviewed / not reviewed, by judge flag.
- Centre: the text, sentence by sentence, with the graph, PENMAN and alignments of the selected sentence.
- Right: the document-level annotation of the document (links between sentences: temporal, coref,
  modal), and the annotation thread of the selected sentence.
- Actions: write feedback; edit the PENMAN of a sentence (validated); set alignments; add or
  remove a document-level link; mark a sentence reviewed.
- Nothing a developer does changes `dataset/` on disk. Exports are separate files (section 7).

## 6. Regeneration per sentence (done in this change)

Editing a document no longer re-parses everything. The server matches the saved sentences with
the stored ones by text (`apps/api/src/modules/editor/domain/match-sentences.ts`): unchanged
sentences keep their row and graph; new or edited ones are parsed again, and the web asks only
for the sentences whose graph is missing. A parse that finishes after its sentence was edited is
dropped instead of failing on a deleted id.

## 7. Export for training

A script (not an endpoint) writes the accepted annotations to the same JSONL format the parser
trains on, with the source document and the author. Developer-made graphs are labelled as such
(`tier: reviewed`), never silently mixed into gold or silver. The gate runs on every export.

## 8. Open decisions (need the user)

1. **Writer: parse or not?** Option A: parse every save but never send the graph (costs compute,
   keeps the graph ready for a future editing feature). Option B: parse only when the user goes to
   the graph mode (cheaper, more waiting on first view). Recommendation: A.
2. **Are writers' texts ever used for training?** Recommendation: never, unless the writer opts in
   per document.
3. **Developer edits: free PENMAN or structured tools?** Free PENMAN is fast but easy to break; tools
   (add node, add role) are slower to build. Recommendation: free PENMAN first, validated on save.
4. **Do developer annotations need review before they count?** Recommendation: a second developer
   accepts them (`accepted`), and only accepted ones are exported.
5. **Who can grant `developer`?** Recommendation: `users.manage` only (as today).
6. **Public landing vs. accounts:** the landing shows the project and the examples to anyone; the
   dataset itself stays behind sign-in.

## 9. Phases

| phase | content | depends on |
|---|---|---|
| 0 | per-sentence regeneration; landing describes the three modes and the project | done |
| 1 | `editor.graph` and `developer` permissions; server-side filtering; UI per mode; migration of current editors | decision 1 |
| 2 | dataset import as read-only `dataset` documents, by stage | the export format of `datasetGeneration/data/` |
| 3 | developer view: browse, read text, graphs, alignments, document-level links | phase 2 |
| 4 | annotations and graph edits with validation and versions | decisions 3, 4 |
| 5 | export to the training format, with review status | phase 4 |

## 10. Not verified / risks

- No security review of the permission split yet: it must be tested with a writer account that
  calls the graph endpoints directly.
- Dataset documents are shared by many developers at once: concurrent edits of one sentence need a
  rule (last write wins, or a lock per sentence). Not decided.
- The dataset's licence and the people who annotated it must be recorded before outside
  collaborators get access (see `umr_curated/README.md` for the release licence, CC BY-SA 4.0).
