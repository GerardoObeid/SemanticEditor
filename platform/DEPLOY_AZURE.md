# Deploying the platform on Azure: checklist

Status on 2026-12-06. Written from a read of the code and config; nothing here has been deployed.
Secret values are never written in this file: only variable names.

## 1. Ready today

- Sign-in through OIDC, with server-side sessions (opaque cookie, hashed token, CSRF token, idle and absolute expiry).
- Deny-by-default guards: AuthGuard, PermissionGuard (`@RequirePermission`), CsrfGuard, and an origin check on every request.
- Permissions as rows: `editor`, `editor.debug`, `users.manage`, `developer`. Operator command: `pnpm --filter @semproj/api user:grant <email> <permission> [--revoke]`.
- Access requests (new today): any account can ask for `editor`, `editor.debug` or `developer`. Only `users.manage` decides, in People & access, with a counter in the sidebar. `users.manage` itself is never requested.
- Read-only dataset section and annotation guidelines (developer permission only).
- Migrations: Drizzle SQL in `apps/api/drizzle/`, applied by `tools/local-migrate.mjs` with an advisory lock and a hash check. Migration `0004` (access requests) was applied locally today.
- `GRAPH_PARSER_MODE=fixture` is refused when `NODE_ENV=production`.
- `pnpm check` passes (typecheck and build of contracts, api and web).

## 2. Blockers before any public deployment

| #   | Where                                                                         | What                                                                                                                                                                                                                    | Needed                                                                                                        |
| --- | ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| B1  | `apps/api/src/modules/auth/auth.controller.ts` (sign-in and callback cookies) | `sessionCookieOptions(false)`: the `secure` flag is hard-coded off                                                                                                                                                      | Set it from `NODE_ENV` or config. Cookies must be `Secure` on https.                                          |
| B2  | `auth.controller.ts` `register()` and `users.service.ts` `createUser()`       | Accounts are pre-created with `oidcSubject = email`. This only matches the mock IdP. With a real IdP the subject differs, so the account never matches, and anyone can register any email before its owner (squatting). | Decide how accounts exist in production (see decision D2). Remove or restrict the public `register` endpoint. |
| B3  | `tools/mock-idp`                                                              | Login with any password; the subject is the email.                                                                                                                                                                      | Not deployed. Replace with the real IdP (`OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`).              |
| B4  | `apps/api/src/main.ts`                                                        | The API listens on `127.0.0.1` only.                                                                                                                                                                                    | In a container it must listen on all interfaces behind the ingress.                                           |
| B5  | Web app                                                                       | Dev only: Vite server and `/api` proxy to 4317. No production build is served.                                                                                                                                          | Serve the built web app and `/api` from one public origin (cookies and the origin check depend on it).        |
| B6  | No Dockerfile, no infrastructure as code                                      | Nothing builds or runs the services in a container yet.                                                                                                                                                                 | One Dockerfile for the API, one for the web build (or a static host), one for the parser.                     |
| B7  | `docker-compose.yml`                                                          | Postgres with `fsync=off`, `synchronous_commit=off`, `full_page_writes=off`, and a password in the file.                                                                                                                | Local only. Azure Database for PostgreSQL with TLS and real credentials.                                      |
| B8  | Database roles                                                                | `schema.ts` says the runtime role has SELECT/INSERT/UPDATE/DELETE only and migrations run as a separate role. The runtime role is not created anywhere yet.                                                             | Create both roles in the Azure database; `DATABASE_URL` for the app, `MIGRATION_DATABASE_URL` for migrations. |
| B9  | Parser (`serving/parser`)                                                     | Not containerized. Needs Python with torch, transformers and peft; downloads `Qwen/Qwen3-1.7B` from Hugging Face at start-up; `device: auto` falls back to CPU without a GPU.                                           | Pre-bake or cache the base model in the image; choose GPU or CPU (decision D4).                               |
| B10 | Bundles                                                                       | `apps/api/data/dataset-bundle.json` (about 9 MB) and `guidelines-bundle.json` are read from `process.cwd()/data`.                                                                                                       | Ship them in the image, or mount them; set `DATASET_BUNDLE` and `GUIDELINES_BUNDLE` explicitly.               |
| B11 | `platform/package.json` `test`                                                | No automated tests. Permission rules and access requests are checked by hand only.                                                                                                                                      | At least API tests for the guards, the access-request flow and the migrations before go-live.                 |

## 3. Decisions for you

- **D1 Default permission of a new account.** Today every new account gets `editor`. Kept as it is, unless you want new accounts to start with nothing and request it.
- **D2 Identity provider.** Recommended: Microsoft Entra ID (app registration, redirect `https://<host>/api/auth/callback`), with accounts created by sign-up at the IdP or by you. Then remove `register` (B2).
- **D3 Notifications for requests.** Right now the requests appear in the app with a counter. An email to you needs a mail service (Azure Communication Services or SMTP). Not built.
- **D4 Parser compute.** GPU (Container Apps GPU or an NC-series VM) for speed, or CPU (slower, cheaper). Measure one parse before deciding.
- **D5 Data.** Which documents may be visible to whom. The 100 dataset documents come from open-licence sources; the account list is private.

## 4. Azure resources (proposed)

- Resource group, one region close to users (for example West Europe).
- Azure Database for PostgreSQL Flexible Server: TLS required, private access if possible, two roles (runtime and migration), automatic backups.
- Azure Container Apps environment: the API (port 4317 internal), the parser (internal only, GPU if D4 says so), and the web build (or Azure Static Web Apps).
- Azure Container Registry for the images.
- Azure Key Vault for `SESSION_SECRET`, `OIDC_CLIENT_SECRET`, `DATABASE_URL`, `MIGRATION_DATABASE_URL`. Container Apps reads them as secret references.
- Log Analytics and Application Insights for logs and errors.
- One public host (for example `semproj.<domain>`) with `/` for the web app and `/api` for the API.

## 5. Environment variables (names only)

API: `NODE_ENV=production`, `DATABASE_URL`, `MIGRATION_DATABASE_URL` (migrations only), `API_PORT`, `API_PUBLIC_ORIGIN` (the https origin of the host), `SESSION_SECRET` (at least 16 characters, from Key Vault), `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `GRAPH_PARSER_MODE=http`, `GRAPH_PARSER_URL` (internal URL of the parser), `DATASET_BUNDLE`, `GUIDELINES_BUNDLE`.

LLM keys (`EURECOM_LLM_KEY`, Azure OpenAI): only from the environment or Key Vault, never written to disk (see CLAUDE.md). Note: `platform/.env` and the root `.env` hold other keys; do not copy them into Azure.

## 6. Order of work

1. Fix B1 and B4 (small code changes) and remove or restrict `register` (B2), after D2.
2. Dockerfiles for API and web; run the image locally against a local Postgres with `NODE_ENV=production` to catch config errors.
3. Create the Azure database, the two roles, and run `db:migrate` with the migration role.
4. Entra ID app registration; check sign-in end to end on the staging host.
5. Parser container: measure one parse on CPU and on GPU (D4).
6. Add the API tests for the guards and access requests (B11).
7. Staging check with real accounts: sign-up, request, approve, sign-out, sign-in, and the dataset and guidelines pages for a developer.

## 7. Not verified yet

- Production build served behind one origin (B5): not run.
- The access request flow was run end to end locally today (request, admin approval, permission granted). The local test accounts `requester.test@example.com` and the admin grant of `users.manage` to `obeidgerardo@gmail.com` exist only in the local database.
- Per-sentence regeneration end to end, and the People & access page on mobile: not verified.
