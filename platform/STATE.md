# Platform: state memo

**Session:** 2026-11-28 (second session). First session studied SEMPROJ and wrote
`CONCLUSIONS.md`; this session **built the platform skeleton** in `platform/` per the user's
tech stack (Arrival-Platform-style architecture, adapted).

## What the user decided

- Tech stack: NestJS modular monolith + React/TanStack Query, PostgreSQL + Drizzle, OIDC with
  backend-managed opaque sessions, Zod contracts package, deny-by-default permissions,
  composition-root wiring, ports/adapters for external systems. The names of the reference
  project (organizations, staff, CFDI, Document Search...) are NOT to be replicated.
- **No organizations** and **no audit log**: permissions are per user (`user_permissions`).
  Simplified role model: `admin` (implies all permissions) / `member`.
- Auth will be OIDC locally (mock provider) and an open-source provider later; no Cognito.
- Models/pipeline are not finished: build structure + basics, keep clean seams.

## What exists now (all verified running on 2026-11-28)

- Monorepo (`pnpm` workspaces): `apps/api` (Nest 11, CJS, `nest start --watch` on 4317),
  `apps/web` (Vite + React 18 + TanStack Query + react-router on 4318, proxies /api),
  `packages/contracts` (Zod schemas; built to CJS `dist`, web aliases its TS source),
  `tools/` (local-up.sh, local-migrate.mjs, `mock-idp` = oidc-provider on 15478),
  `docker-compose.yml` (PostgreSQL 17 on 15477).
- Auth: `openid-client` v6 code flow + PKCE; note it needs
  `{ execute: [oidc.allowInsecureRequests] }` as the FIFTH `discovery()` argument for the
  http loopback issuer. OAuth tx in a signed HttpOnly cookie; opaque session cookie
  (sha256 in DB, CSRF token, 8h/30min); `@Public()` exempts sign-in/callback.
- Guards (global): AuthGuard → PermissionGuard → CsrfGuard (+ origin check in main.ts
  middleware). Editor routes require `editor`; traces require `editor.debug`; other users'
  documents answer 404 (ownership is a query predicate).
- Editor: documents (title/text/source), sentences (split on save), one graph per sentence
  (status/parser/penman/nodes/edges), parse runs with decision traces (LOCATE→PLAN→EXECUTE→
  VERIFY→COMMIT) stored in `parse_runs`.
- GraphParser port with 3 adapters: `fixture` (deterministic placeholder graphs, marked
  `placeholder: true`), `http` (POST /parse to GRAPH_PARSER_URL — the contract for the
  future model server), `unavailable` (503). Fixture refused when NODE_ENV=production.
- Web: sign-in → shell with sidebar → editor page: title+textarea, Save, Analyze, sentence
  status strip, per-sentence SVG graph view (GraphView.tsx, no graph library), PENMAN
  collapsible, debug panel (run picker + trace steps) gated by `editor.debug`.
- Seed users: admin@semproj.dev (all permissions), writer@semproj.dev (editor),
  reader@semproj.dev (none → account-not-set-up screen). Grant tool:
  `pnpm --filter api user:grant <email> <permission> [--revoke]`.

## Verified by this session (real runs, not assumptions)

- `pnpm -r typecheck` and `pnpm -r build` pass (contracts, api, web).
- Migrations applied via `tools/local-migrate.mjs` (journal-checked, advisory lock, sha256
  per migration). NOTE: the runtime DB role grants are applied by `local-up.sh`; if you
  migrate by hand, run the GRANT block or the API gets `permission denied for table users`.
- Full OIDC round trip via curl: sign-in → mock idp (login + consent dev interactions) →
  callback → session → `/api/auth/me` returns profile + csrfToken.
- Editor API flow via curl (through the Vite proxy, with Origin + X-CSRF-Token):
  create doc (3 sentences split), parse (fixture), graphs stored, trace readable by admin,
  403 for writer on trace, 403 missing/wrong CSRF, 403 wrong Origin, 404 other user's doc.
- Web serves on 127.0.0.1:4318 (Vite `host: '127.0.0.1'` was required; localhost bound to ::1).

## Gotchas discovered (do not rediscover the hard way)

- `openid-client` v6 refuses plain HTTP without `allowInsecureRequests` (loopback included).
- Nest: `import type` on a constructor-injected class drops the DI metadata → "argument
  Function at index [0]". Import the class for value.
- `nest start --watch` compiles everything in tsconfig `include` (tools/ too) — keep
  tools CommonJS-safe (no `import.meta`).
- pnpm onlyBuiltDependencies in `pnpm-workspace.yaml` (esbuild) — approve-builds needs a TTY.
- Vite dev binds localhost to ::1 by default; set `server.host: '127.0.0.1'`.
- pnpm tools at repo root can't import workspace deps; `local-migrate.mjs` uses
  `createRequire` pointed at apps/api.

## Not done / next candidates

- No tests yet (unit or e2e); the reference design's e2e journeys are the template.
- The `http` parser adapter is untested against a real server (no model server exists yet).
- Model pipeline integration (SEMPROJ `graph_editing/` reuse — see CONCLUSIONS.md §5),
  document-level state, regeneration, the graph-vs-text ablation experiment.
- Deployment: none (local only). No CI yet.

## Session 3 update (2026-11-28, later): sign-out fixed, landing + admin added
- **Sign-out works end to end.** Sessions gained an `id_token` column (migration
  `0001_wandering_vampiro`); `POST /api/auth/logout` returns `{ endSessionUrl }`
  (RP-initiated logout with `id_token_hint`); the web clears cache/CSRF then leaves for the
  IdP, whose end-session page auto-submits and clears `_session`. Verified: platform session
  gone (me → 401), IdP session gone, next sign-in shows a fresh login prompt.
- **Retitled to "Semantic Graph Editor"** (index.html title, sidebar brand, README). No more
  "SEM Platform".
- **Public landing page** (`apps/web/src/app/LandingPage.tsx`): unauthenticated visitors see
  what the project is (write/paste → per-sentence semantic graphs → debug traces), the
  placeholder-parser status note, and a Sign in CTA. Old SignInPage removed.
- **People & access** (`users.manage`): API `modules/users/` (list/create/update under
  `/api/users`) + web `/people` dashboard. Creating an account pre-provisions the user row
  keyed on `(issuer, subject)` — the mock IdP's subject is the email, so the first sign-in
  lands with granted access; duplicate email → 409 `ACCOUNT_EXISTS`. Update replaces the
  permission set in one transaction, changes role/display name, and disabling revokes live
  sessions. Self-disable/self-demote refused (409).
- Verified by real runs: landing 200 with the new title; admin list/create/update flows;
  409s; disabled user's sign-in rejected (401); writer denied on `/api/users` (403);
  `pnpm check` (typecheck + build) passes.
- Gotcha added: running `pnpm build` while `nest start --watch` is up races on `dist/` and
  the watcher's child dies (`Cannot find module dist/main`) — restart the API watcher after
  a manual build, or don't build while watching.


## Environment notes

- Node 22.14 (`.nvmrc`), pnpm 12.18, Docker Desktop (must be running for PostgreSQL).
- Start everything: `bash tools/local-up.sh` once, then `pnpm dev`. Postgres volume persists.

## Session 3 update (continued): user levels removed, landing register added (user request)

- **No user levels (roles) anymore**: the `role` column was dropped from `users`
  (migration `0002_blushing_forge`), from contracts, guards, seed and both UIs. Access is now
  ONLY the per-user permission rows; the old `admin`-implies-all shortcut in PermissionGuard
  is gone. The admin seed user keeps explicit rows for all three permissions.
- **Landing reworked**: one `Sign in` CTA in the nav and one in the hero (no duplicate pair),
  plus a `Create your account` form (email + name) hitting the new public
  `POST /api/auth/register`. A registered account starts with no capabilities; the success
  message points to sign-in. `CsrfGuard` now honors `@Public()` (register is a public
  mutation still bound by the exact-Origin middleware); duplicate email answers 409
  `ACCOUNT_EXISTS`.
- Verified by real runs: register 201 / duplicate 409 / cross-origin 403 / invalid email
  validation; registered account signs in with `permissions: []` and no `role` anywhere;
  admin list/create/update without role fields; self-disable still 409; unpermitted user
  denied on editor (404-style); `pnpm check` passes.
- Dev servers left RUNNING after this change (api 4317, web 4318, mock-idp 15478, postgres
  15477). Postgres had been stopped earlier and was started again for the migration.

- Landing redesigned (user request): split hero (copy + demo card), dark gradient hero,
  single CTA, icon feature cards. Demo graph added (`LandingDemoGraph.tsx`): static
  hand-laid-out AMR-style parse of SEMPROJ d0218-s015 ("Pay attention to recent hits...")
  showing what the editor produces. Web typecheck + production build pass; page opened in
  the user's browser panel for review.
- Landing bottom homologated (user request): dark "journey" section (steps 01-03, glassy
  cards) with an animated flow strip (sentence -> parser -> semantic graph, pulsing dots),
  register moved into a dark gradient-border panel with dark inputs, footer with brand.
  Scroll-reveal animations (IntersectionObserver) on demo/cards/steps/register, with
  prefers-reduced-motion fallbacks. Typecheck + build pass.

- **Silent-resume bug found with a real-browser repro (Playwright/Chromium)**: after Sign
  out, the mock IdP's RP-initiated logout destroyed the session record but issued a NEW
  session cookie that retained the login, so the next Sign in showed the consent page
  ("Continue") and returned the OLD account without credentials. Fix: the authorization
  request now sends `prompt=login` (oidc.service), so the IdP always re-authenticates.
  Verified in Chromium: writer -> sign out -> sign in as admin lands as admin; reader path
  still shows the account-not-set-up screen. pnpm check passes.
- Demo card got a Graph/PENMAN toggle (user request): the demo card header holds a segmented
  control; the PENMAN view renders the real d0218-s015 source with light syntax coloring
  (roles blue, concepts bold, values amber) via PenmanView in LandingDemoGraph.tsx. Verified
  in Chromium: default graph, toggle to penman shows the source (22 role spans), back to
  graph. Typecheck + build pass.
- Demo graph now shows grammatical/semantic features as chips under nodes (user request):
  aspect/mode on pay-01, person+number on `person`, number on hit/classic/gem, aspect on
  surprise-01/delight-01 (9 chips total, amber pills). Graph caption updated to say every
  feature of the parse is kept. Verified in Chromium; typecheck + build pass.

## Session 3 update (continued): editor v2 — view modes + prompt bar (user request)

- **Editor redesigned**: toolbar row (title + view toggle), rounded panels, softer shadows.
  View modes with a segmented control: `Text` (plain edition, no graph, centered column),
  `Split` (text + graph side by side, default), `Graph` (graph focus) — the "compare editions
  with and without graph" switch.
- **Prompt bar** at the bottom of the editor: input + Send (Enter works). New seam:
  `document_prompts` table (migration `0003_neat_hercules`, grants applied), API
  GET/POST `/api/editor/documents/:id/prompts` (ownership in the query), status stays
  `received` until the model pipeline exists. The UI shows the last 3 prompts with status
  badges and a hint that nothing acts on them yet.
- **Fixed a real pre-existing bug found by the browser test**: creating an empty document
  ("New") crashed with 500 (`values() must be called with at least one value` — Drizzle
  insert with empty sentences array). createDocument now skips the insert when there are no
  sentences.
- Verified in Chromium: split/text/graph toggles hide and show panes correctly; prompt round
  trip stores and lists with `received` badge; doc create with empty text works.
  `pnpm check` passes.
- Prompt bar restyled as a mini chat (user request): header with gradient assistant avatar +
  status note, thread of bubbles (user prompt right/accent, assistant receipt with check icon
  and time on the left, last 5 in chronological order), input with icon and Send button with
  paper-plane icon. Verified in Chromium (2 prompts -> 2 user bubbles + 2 receipts);
  typecheck + build pass.
- Document rail column removed (user request): the editor is a single column now; the
  document list lives in a "Documents (n) ▾" dropdown in the toolbar (backdrop close,
  New / Paste text actions inside, current doc highlighted). Verified in Chromium: open,
  create from menu, switch docs; typecheck + build pass.
