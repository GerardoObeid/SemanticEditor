// Local mock OIDC provider (oidc-provider). Development only: type any email as
// the username, any password; the subject is the email itself. Production will
// use a real open-source provider; the API only talks standard OIDC.
import { Provider } from "oidc-provider";

const PORT = Number(process.env.MOCK_IDP_PORT ?? 15478);
const ISSUER = `http://127.0.0.1:${PORT}`;

const configuration = {
  features: {
    devInteractions: { enabled: true }, // built-in login page: type an email, any password
    registration: { enabled: false },
    rpInitiatedLogout: {
      enabled: true,
      // Local development mock: skip the "are you sure" page and log out right away.
      logoutSource: async (ctx, form) => {
        ctx.body = `<!DOCTYPE html><html><body>${form}<script>document.forms[0].submit()</script></body></html>`;
      },
    },
  },
  clients: [
    {
      client_id: "semproj-web",
      client_secret: "semproj-web-secret",
      redirect_uris: ["http://127.0.0.1:4420/api/auth/callback"],
      post_logout_redirect_uris: ["http://127.0.0.1:4420"],
      grant_types: ["authorization_code", "refresh_token"],
      response_types: ["code"],
      token_endpoint_auth_method: "client_secret_basic",
    },
  ],
  claims: {
    profile: ["name"],
    email: ["email"],
  },
  findAccount: async (_ctx, id) => ({
    accountId: id,
    async claims(use, scope) {
      void use;
      void scope;
      return { sub: id, email: id, name: id.split("@")[0] ?? id };
    },
  }),
  // Keep subjects as typed: the API matches users by (issuer, subject).
  conformIdTokenClaims: false,
};

const provider = new Provider(ISSUER, configuration);
provider.listen(PORT, "127.0.0.1", () => {
  console.log(
    `mock OIDC provider on ${ISSUER} (discovery at ${ISSUER}/.well-known/openid-configuration)`,
  );
});
