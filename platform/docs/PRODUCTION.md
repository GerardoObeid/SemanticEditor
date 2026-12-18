# Putting the platform in production

Status: written on 2026-12-15 from the code. Nothing here has been deployed. For the Azure resource
list see `DEPLOY_AZURE.md`; this page covers sign-in with a real identity provider and the settings
that change between development and production.

## Real sign-in: it is already OIDC

The sign-in is standard OpenID Connect (authorization code with PKCE) through `openid-client`. The
"mock" is only a small server in `tools/mock-idp` that we run on our machine. To use a real provider
you change three environment variables and register the app at the provider; no code change.

1. **Choose a provider.** Anything that speaks OIDC works: Microsoft Entra ID (recommended in
   `DEPLOY_AZURE.md`), Google, Keycloak, Auth0. EURECOM accounts, if the school has an OIDC provider,
   are the same idea.
2. **Register the app** at the provider as a _web application_ with the redirect URI
   `https://<your host>/api/auth/callback` and the sign-out redirect `https://<your host>/`.
   Ask for the scopes `openid profile email` (the app already requests them). You get a client id and a
   client secret.
3. **Set the variables** (names only; values go in the secret store, never in git):

   | variable                       | value                                                                                               |
   | ------------------------------ | --------------------------------------------------------------------------------------------------- |
   | `OIDC_ISSUER`                  | the provider's issuer URL (the app reads `/.well-known/openid-configuration` from it)               |
   | `OIDC_CLIENT_ID`               | from the registration                                                                               |
   | `OIDC_CLIENT_SECRET`           | from the registration                                                                               |
   | `API_PUBLIC_ORIGIN`            | `https://<your host>` (must be https in production)                                                 |
   | `NODE_ENV`                     | `production`                                                                                        |
   | `AUTH_ALLOWED_EMAIL_DOMAINS`   | e.g. `eurecom.fr` (comma list). Only these may sign in; the provider must say the email is verified |
   | `AUTH_NEW_ACCOUNT_PERMISSIONS` | what a first sign-in gets, comma list. Default `editor`; `""` for nothing                           |

Microsoft Entra ID: issuer `https://login.microsoftonline.com/<tenant id>/v2.0`. Google: issuer
`https://accounts.google.com`.

### How accounts work with a real provider

- The key of an account is the pair (issuer, subject) that the provider asserts, never the email.
- First sign-in creates the account with `AUTH_NEW_ACCOUNT_PERMISSIONS`.
- If an administrator created the account by email before (People & access), it holds the email as a
  placeholder. At the first sign-in, if the provider says the email is verified, the account is bound to
  the real subject once. From then on only the subject matters.
- The public "create an account" form is off in production (`/api/auth/options` tells the page, and the
  `register` endpoint answers 403). Accounts appear at the first sign-in.
- Give people more than the default by approving their requests in People & access, or with
  `pnpm --filter @semproj/api user:grant <email> <permission>` (permissions: `editor`, `editor.debug`,
  `developer`, `review`, `review.admin`, `users.manage`).
- The first administrator: sign in once, then grant `users.manage` and `review.admin` with the operator
  command above.

### What changed in the code for this (2026-12-15)

- Cookies are `Secure` when `NODE_ENV=production` (was blocker B1).
- `AUTH_SELF_REGISTER` and the production check close the public registration (B2); the placeholder
  binding above replaces the "subject = email" assumption.
- `AUTH_ALLOWED_EMAIL_DOMAINS`, `AUTH_NEW_ACCOUNT_PERMISSIONS`: new.
- The API refuses to start in production with a non-https `API_PUBLIC_ORIGIN`, with the fixture parser,
  or with `AUTH_SELF_REGISTER=true`.

### Not verified

- A real provider end to end: nothing was run against Entra, Google or any real issuer. Only the mock
  was run. The first thing to do at staging is one full sign-in, one sign-out and one first-time account.
- The mock provider does not send `email_verified`, so with `AUTH_ALLOWED_EMAIL_DOMAINS` set the mock is
  refused (on purpose). Test the domain list only with a real provider.
- Some providers only return the email in the ID token, not in the userinfo endpoint. The code reads
  userinfo and falls back to the subject; if emails come out as ids at staging, that is the place to fix
  (`modules/auth/oidc.service.ts`).

## The rest of production

| setting                     | development                        | production                                                                                    |
| --------------------------- | ---------------------------------- | --------------------------------------------------------------------------------------------- |
| `DATABASE_URL`              | local docker Postgres (`15477`)    | managed Postgres, TLS, runtime role (SELECT/INSERT/UPDATE/DELETE only)                        |
| `MIGRATION_DATABASE_URL`    | same database, owner role          | a separate migration role, used only by `pnpm db:migrate`                                     |
| `SESSION_SECRET`            | any 16+ characters                 | random, from the secret store                                                                 |
| `GRAPH_PARSER_MODE`         | `fixture`                          | `http` with `GRAPH_PARSER_URL` (fixture is refused)                                           |
| `EDITOR_SERVICE_URL`        | `http://127.0.0.1:8102`            | internal URL of `serving/editor`                                                              |
| `FRAMES_SERVICE_URL`        | `http://127.0.0.1:8103`            | internal URL of `serving/frames` (PropBank frame lookup)                                      |
| `REVIEW_EXPORT_DIR`         | `dataset/data/v3/review/incoming`  | unset: exports are downloads                                                                  |
| dataset and guidelines data | built by `tools/build_*_bundle.py` | ship `apps/api/data/` with the image or mount it; set `DATASET_DATA_DIR`, `GUIDELINES_BUNDLE` |

Order of work (the same as `DEPLOY_AZURE.md` section 6, with what is done):

1. Done in code: Secure cookies, registration closed, domain list, https check (this page).
2. Still open: Dockerfiles (API, web build, parser, editor locator, frames), serving the web build and
   `/api` from one origin, the API listening on all interfaces behind the ingress (B4, B5, B6).
3. Create the database and both roles; `pnpm db:migrate` with the migration role. Migration `0006`
   creates `review_comments`.
4. Register the app at the provider; check one sign-in on staging.
5. Run the three Python services (parser 8101, editor 8102, frames 8103) in containers. The frames
   service loads `BAAI/bge-base-en-v1.5` at start (about 1 GB of memory; CPU is enough).
6. API tests for the guards, access requests and review (none exist yet, B11).

## Services in development

`pnpm dev` starts: mock sign-in (15478), parser (8101), editor locator (8102), PropBank frames (8103),
API (4421), web (4420). Output goes to `.logs/`; `pnpm logs [name]` follows it and `pnpm dev:stop`
frees the Python ports.
