# Semantic Graph Editor

This is the platform of our SEMPROJ semester project: you write or paste a text, and we show
each sentence as its semantic graph (UMR, PENMAN) while you write. The editor works on the whole
document; the graph is the document's graph, with the sentences connected in reading order.

We built it as a TypeScript monorepo: a NestJS modular monolith API, a React web app, Zod contracts shared by
both, PostgreSQL through Drizzle. The model (the Qwen3-1.7B LoRA sentence parser) runs as a
separate service.

## Quick start

```bash
bash tools/local-up.sh     # .env, dependencies, PostgreSQL (15477), migrations, seed
pnpm dev                   # mock OIDC (15478), parser (8101), editor locator (8102), PropBank frames (8103), API (4421), web (4420)
```

Open http://127.0.0.1:4420. Visitors who are not signed in get the landing page. The mock
identity provider accepts any password; the subject is the email. Seeded accounts:

| account              | permissions                                                         |
| -------------------- | ------------------------------------------------------------------- |
| `admin@semproj.dev`  | editor, editor.debug, users.manage, developer, review, review.admin |
| `writer@semproj.dev` | editor, developer, review                                           |
| `reader@semproj.dev` | none (the "Account not set up" page, with a request form)           |

Permissions are per user (rows in `user_permissions`), deny by default. There are no
organizations and no user levels.

Operator command, from the terminal:

```bash
pnpm --filter @semproj/api user:grant <email> <editor|editor.debug|developer|review|review.admin|users.manage> [--revoke]
```

## What works today

- **Sign-in** (OIDC, authorization code with PKCE): a short-lived signed cookie binds the
  transaction to the browser. The session is opaque, and we store it as a SHA-256 hash with a CSRF token,
  8 h absolute and 30 min idle expiry. Logout also ends the provider session.
- **Editor**: write or paste a text; on save we keep the graphs of unchanged sentences and parse
  again only the new or edited ones (`domain/match-sentences.ts`). The graph view has zoom, drag
  to pan, a PENMAN view, and a full-size mode (Esc leaves it). We record parse decisions per
  run; users with `editor.debug` can read them in the debug panel.
- **Access requests**: any account can ask for `editor`, `editor.debug` or `developer`. Only
  `users.manage` approves or denies, in People & access, where pending requests show a counter.
  Nobody can request `users.manage`.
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

`apps/api/data/` holds two files that the API serves read-only. We generate them and do not version them:

```bash
venv/bin/python platform/tools/build_dataset_bundle.py     # reads dataset/data
venv/bin/python platform/tools/build_guidelines_bundle.py  # reads dataset/guidelines
```

The dataset bundle reads the reviewed set from `dataset/data/v3/reviewed` (v2 is frozen) and the model output from `dataset/data/v3/expansion/model_output`: sentence graphs from `sentences.jsonl`, document-level links from `documents.jsonl` (written by a model and checked by rules and a model, not by people), the split from `splits.json`, and domain and source from `dataset/corpus/raw.jsonl`. The documents of the first dataset (`old40_*` sets) are the gold "training" stage; the other v2 documents are the "new" stage. the word alignments are the ones stored in `sentences.jsonl` (rule-based, then reviewed), listed only for graph variables.

## More documents

- `docs/REVIEW.md`: review comments on dataset sentences (permissions, record, export, API).
- `docs/PRODUCTION.md`: signing in with a real identity provider and the settings that change in production.
- `DEPLOY_AZURE.md`: the Azure checklist.

## Commands

```bash
pnpm check        # typecheck and build of contracts, api and web
pnpm db:generate  # migration after a Drizzle schema change
pnpm db:migrate   # apply migrations as the migration role
pnpm db:seed      # (re)seed the three accounts
```

## Known gaps

- We have no automated tests yet. We check permissions, access requests and migrations by hand.
- The session cookie is `SameSite=Lax` and not `Secure`; the origin check is exact. We must change both
  before deployment.
- We have not built the editing actions (developer annotation, graph edits, export for training).
- We have not measured the graph-versus-text question yet: before we claim a benefit, the platform must make an ablation
  (rewrite with and without the graph) a first-class experiment.
- Dataset documents are shared; concurrent edits of one sentence need a rule, and we have not decided one yet.
- Before outside collaborators get access to the dataset, we must record its licence and annotators (the release licence is CC BY-SA 4.0, see `umr_curated/README.md`).

## Decisions still open

We have not decided yet who may improve and annotate the dataset, or who may use which features. These questions depend on that:

1. Should a writer's text be parsed on every save, or only when the graph is opened? We lean towards every save.
2. A writer's text is not used for training unless the writer agrees, document by document.
3. Should developers edit PENMAN freely (checked when they save), or only through structured tools?
4. Should a second developer accept an annotation before it is exported?
