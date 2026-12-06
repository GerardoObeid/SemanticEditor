# Semantic Graph Editor

The graph-based text editing tool (SEMPROJ `platform/`): write or paste text and watch every
sentence become a semantic graph while you write. A TypeScript monorepo: a NestJS modular
monolith API and an independent React build, PostgreSQL through Drizzle. This is the
**structure and the basics**: a public landing page, sign-in, document editor, graph
visualization, debug mode, a People & access dashboard, and the adapter seams where the UMR
models will plug in when they are ready.

Architecture decisions inherited from the reference design: presentation → application →
domain; infrastructure implements application ports; `app.module.ts` / `infrastructure.module.ts`
is the composition root; HTTP validation (Zod, from `packages/contracts`) happens before use
cases; opaque backend-managed sessions; deny-by-default permissions attached to **users**
(no organizations, no audit log for now).

## Quick start

```bash
bash tools/local-up.sh     # .env, deps, PostgreSQL (15477), migrations, seed
pnpm dev                   # mock OIDC (15478) + API (4317) + web (4318)
```

Open http://127.0.0.1:4318. Unauthenticated visitors see the **landing page** explaining the
project, with one **Sign in** button and a **create account** form (a new account can use the editor
and create documents right away). The mock provider accepts any email as username, any password;
the subject is the email. Seeded users (access is per person, there are no user levels):

| user | permissions |
|---|---|
| `admin@semproj.dev` | editor, editor.debug, users.manage |
| `writer@semproj.dev` | editor |
| `reader@semproj.dev` | none (account-not-set-up screen) |

Accounts reach the platform two ways: **self-registered on the landing page** (they get the
editor permission immediately) or **created by a manager in People & access** (with the
permissions chosen there). Grant from
the terminal with `pnpm --filter api user:grant <email> <editor|editor.debug|users.manage> [--revoke]`.

## What works today

- **Sign-in**: OIDC authorization-code flow with PKCE (`openid-client`), the transaction
  (verifier/state/nonce) bound to the browser by a short-lived signed HttpOnly cookie; the
  callback consumes it, matches or creates the user by `(issuer, subject)`, and issues an
  opaque session cookie (server stores the SHA-256 hash, CSRF token, 8 h absolute /
  30 min idle expiry). Logout revokes the session and ends the provider session via
  RP-initiated logout (`id_token_hint`); a later sign-in asks for credentials again.
- **Editor**: create a document (write or paste), title + text, save (sentences are split
  and stored; saving changed text keeps the graphs of unchanged sentences and parses again only the new or edited ones (`domain/match-sentences.ts`), Analyze runs the parser adapter
  over every sentence and stores one graph per sentence (status, PENMAN source, nodes/edges).
- **Graph visualization**: per-sentence SVG view next to the text, with node kinds
  (root/event/entity/concept), roles on the edges, and the raw PENMAN in a collapsible panel.
- **Debug mode**: every parse run records its decision trace (LOCATE → PLAN → EXECUTE →
  VERIFY → COMMIT); the debug panel in the web lets a user with `editor.debug` pick a run and
  read the steps. Users without the permission get 403; documents of other users answer 404.
- **People & access**: a `users.manage` dashboard (web route `/people`, API under `/api/users`)
  that lists users, creates accounts (provisioning: the row is keyed on `(issuer, subject)`,
  so the first sign-in lands with the granted access), grants/revokes permissions, and
  disables accounts (which revokes their live sessions). A manager cannot disable their own
  account. Accounts created for the mock provider key on the email, which is its subject
  convention — a real IdP must provision by its real subject.
- **Model seam**: the editor depends on the `GraphParser` port only. `GRAPH_PARSER_MODE`
  chooses the adapter: `fixture` (deterministic placeholder graphs, development default),
  `http` (POST `/parse` to `GRAPH_PARSER_URL`; the contract for the future model server is in
  `apps/api/src/modules/editor/ports/graph-parser.port.ts`), `unavailable` (503).
  Fixtures are refused in production.

## Project structure

```text
apps/api/src/
  config.ts                environment parsing (fixture refused in production)
  app.module.ts            composition root: providers + global guards + problem filter
  infrastructure.module.ts CONFIG / DB / GRAPH_PARSER adapters (the composition seam)
  database/                Drizzle schema, client, seed
  http/                    AuthGuard, PermissionGuard, CsrfGuard, ZodValidationPipe, ProblemFilter
  modules/auth/            OIDC (openid-client), opaque sessions, sign-in/callback/logout/me
  modules/users/           People & access: list, create (provisioning), role/permissions/disable
  modules/editor/
    controller/service     use cases; ownership is a predicate of every query
    domain/                pure logic: sentence splitting, placeholder graphs, graph invariants
    ports/graph-parser.port.ts   the model seam (fixture adapter implements it today)
    adapters/              fixture | http | unavailable parser adapters
    editor.repository.ts   all Drizzle access, transactions for document+sentences
apps/web/src/
  app/                     landing page, shell, People & access, account-not-set-up, routes
  editor/                  editor page (text, sentence strip, graph, debug panel)
  graph/GraphView.tsx      dependency-free SVG graph rendering
  lib/                     typed HTTP client (CSRF header, no 4xx retries), query keys
packages/contracts/        Zod schemas shared by API validation and web types; endpoint list
tools/                     local-up.sh, local-migrate.mjs, mock-idp (oidc-provider)
apps/api/drizzle/          generated migrations (checked in)
```

## Commands

```bash
pnpm check                       # typecheck + build all packages
pnpm db:generate                 # generate a migration after changing the Drizzle schema
pnpm db:migrate                  # apply migrations as the migration role (advisory lock)
pnpm db:seed                     # (re)seed the three users and their permissions
docker compose stop              # stop PostgreSQL, keep the volume
```

## Deliberate simplifications (change with a reason)

- No organizations, no user levels, no audit log: access is a list of permissions as rows on
  the user (`user_permissions`), read for each request. The reference design's org/owner/staff
  and role layers were dropped on purpose; if a permission set needs grouping later, that is a
  deliberate new decision.
- No tickets module yet; the Help/ticket pattern can be added following the same module shape.
- The session cookie is `SameSite=Lax`, not `Secure`, and CSRF demands an exact `Origin`
  match — correct for the loopback dev origins; revisit with deployment.
- Migrations run as `semproj_migrator`; the runtime role `semproj_app` has only
  SELECT/INSERT/UPDATE/DELETE (enforced by `local-up.sh`, which also grants table privileges).
- The fixture parser is a placeholder, clearly labeled in the graph nodes (`placeholder: true`)
  and in the debug trace; never a source of truth about the text.
