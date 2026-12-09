# Semantic Graph Editor

The platform of the SEMPROJ semester project: write or paste a text, and each sentence is
shown as its semantic graph (UMR, PENMAN) while you write. The editor works on the whole
document; the graph is the document's graph, sentences connected in reading order.

A TypeScript monorepo: a NestJS modular monolith API, a React web app, Zod contracts shared by
both, PostgreSQL through Drizzle. The model (the Qwen3-1.7B LoRA sentence parser) runs as a
separate service.

## Quick start

```bash
bash tools/local-up.sh     # .env, dependencies, PostgreSQL (15477), migrations, seed
pnpm dev                   # mock OIDC (15478), parser (8101), API (4317), web (4318)
```

Open http://127.0.0.1:4318. Visitors who are not signed in see the landing page. The mock
identity provider accepts any password; the subject is the email. Seeded accounts:

| account              | permissions                                               |
| -------------------- | --------------------------------------------------------- |
| `admin@semproj.dev`  | editor, editor.debug, users.manage                        |
| `writer@semproj.dev` | editor                                                    |
| `reader@semproj.dev` | none (the "Account not set up" page, with a request form) |

Permissions are per user (rows in `user_permissions`), deny by default. There are no
organizations and no user levels.

Operator command, from the terminal:

```bash
pnpm --filter @semproj/api user:grant <email> <editor|editor.debug|developer|users.manage> [--revoke]
```

## What works today

- **Sign-in** (OIDC, authorization code with PKCE): the transaction is bound to the browser by a
  short-lived signed cookie. The session is opaque, stored as a SHA-256 hash with a CSRF token,
  8 h absolute and 30 min idle expiry. Logout also ends the provider session.
- **Editor**: write or paste a text; saving keeps the graphs of unchanged sentences and parses
  again only the new or edited ones (`domain/match-sentences.ts`). The graph view has zoom, drag
  to pan, a PENMAN view, and a full-size mode (Esc leaves it). Parse decisions are recorded per
  run; users with `editor.debug` can read them in the debug panel.
- **Access requests**: any account can ask for `editor`, `editor.debug` or `developer`. Only
  `users.manage` approves or denies, in People & access, where pending requests show a counter.
  `users.manage` is never requested.
- **Display name**: each account edits its own name from the header (pencil).
- **Home**: the project paragraph, the account's access, and its documents.
- **Dataset construction** (`developer`): our documents by stage, with each sentence's graph,
  alignments and document-level links, read-only.
- **Guidelines** (`developer`): our annotation rules, with each citation of the official UMR 0.9
  sections opening its original text.

## Project structure

```text
apps/api/src/
  config.ts                  environment parsing (fixture parser refused in production)
  app.module.ts              composition root
  database/                  Drizzle schema, client, seed
  http/                      guards (auth, permission, CSRF), validation, problem filter
  modules/auth/              OIDC, sessions, sign-in / callback / logout / me, display name
  modules/users/             user administration (operator tools)
  modules/access/            access requests
  modules/dataset/           read-only dataset and guidelines bundles
  modules/editor/            documents, sentences, graphs, parser port and adapters
apps/api/data/               generated bundles (git-ignored; see below)
apps/web/src/
  app/                       landing, shell, home, People & access, access requests, app.css
  editor/                    editor page, debug panel
  dataset/                   Dataset construction and Guidelines pages
  graph/                     SVG graph view, PENMAN formatting
  lib/                       typed HTTP client, hooks, query keys
packages/contracts/          Zod schemas and endpoint names shared by API and web
tools/                       build_dataset_bundle.py, build_guidelines_bundle.py, local-up.sh, mock-idp
apps/api/drizzle/            generated migrations (checked in)
```

## Data bundles

`apps/api/data/` holds two files that the API serves read-only. They are generated, not versioned:

```bash
venv/bin/python platform/tools/build_dataset_bundle.py     # reads dataset/data
venv/bin/python platform/tools/build_guidelines_bundle.py  # reads dataset/guidelines
```

The dataset bundle reads the final data: sentence graphs from `dataset/data/v1/clean_docs.jsonl` (the 40 training documents are the `old40` rows, for their split and original text), silver document-level annotation from `dataset/data/doclevel/*.json`, and domain and source from `dataset/corpus/raw.jsonl`. Word alignments are computed by the rule-based aligner (`pipeline/aligner.py`).

## Commands

```bash
pnpm check        # typecheck and build of contracts, api and web
pnpm db:generate  # migration after a Drizzle schema change
pnpm db:migrate   # apply migrations as the migration role
pnpm db:seed      # (re)seed the three accounts
```

## Known gaps

- No automated tests yet. Permissions, access requests and migrations are checked by hand.
- The session cookie is `SameSite=Lax` and not `Secure`; the origin check is exact. Both must
  change before deployment (see `DEPLOY_AZURE.md`).
- Editing actions (developer annotation, graph edits, export for training) are not built.
- The graph-versus-text question is not measured yet: the platform must make an ablation
  (rewrite with and without the graph) a first-class experiment before claiming a benefit.
- Dataset documents are shared; concurrent edits of one sentence need a rule, not decided yet.
- Before outside collaborators get access to the dataset, its licence and annotators must be
  recorded (the release licence is CC BY-SA 4.0, see `umr_curated/README.md`).

## Decisions still open (for the user)

1. Writers: parse on every save, or only when the graph is opened? (Recommendation: every save.)
2. Writers' texts are never used for training unless the writer opts in per document.
3. Developer edits: free PENMAN validated on save first, or structured tools?
4. Do developer annotations need a second developer's acceptance before export?
