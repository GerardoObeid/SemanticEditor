import { resolve } from "node:path";
import { z } from "zod";

// Environment parsing happens once, before anything else runs. Fixture adapters
// are refused in production (GRAPH_PARSER_MODE=fixture is a development tool).
const envSchema = z.object({
  DATABASE_URL: z.string().min(1),
  API_PORT: z.coerce.number().int().default(4421),
  API_PUBLIC_ORIGIN: z.string().url().default("http://127.0.0.1:4420"),
  SESSION_SECRET: z.string().min(16),
  OIDC_ISSUER: z.string().url(),
  OIDC_CLIENT_ID: z.string().min(1),
  OIDC_CLIENT_SECRET: z.string().min(1),
  GRAPH_PARSER_MODE: z.enum(["fixture", "http", "unavailable"]).default("fixture"),
  GRAPH_PARSER_URL: z.string().url().optional(),
  // The editor's locate and preview service (serving/editor, port 8102).
  EDITOR_SERVICE_URL: z.string().url().default("http://127.0.0.1:8102"),
  // PropBank frame lookup, read-only (serving/frames, port 8103).
  FRAMES_SERVICE_URL: z.string().url().default("http://127.0.0.1:8103"),
  // Where "export accepted comments" writes its jsonl batch. Unset: nothing is written to disk and the
  // page offers the batch as a download (production). Development default: the dataset incoming folder.
  REVIEW_EXPORT_DIR: z.string().optional(),
  // Who may sign in and what a new account starts with (see platform/docs/PRODUCTION.md).
  // AUTH_ALLOWED_EMAIL_DOMAINS: comma list, e.g. "eurecom.fr"; unset = any account of the provider.
  AUTH_ALLOWED_EMAIL_DOMAINS: z.string().optional(),
  // Permissions given to an account the first time it signs in, comma list; "" = none.
  AUTH_NEW_ACCOUNT_PERMISSIONS: z.string().default("editor"),
  // The public "create an account" form. Only meaningful with the mock provider: refused in production.
  AUTH_SELF_REGISTER: z.enum(["true", "false"]).optional(),
  NODE_ENV: z.enum(["development", "test", "production"]).default("development"),
});

export type Config = z.infer<typeof envSchema>;

export function loadConfig(): Config {
  const parsed = envSchema.safeParse(process.env);
  if (!parsed.success) {
    const issues = parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ");
    throw new Error(`invalid environment: ${issues}`);
  }
  const config = parsed.data;
  if (config.NODE_ENV === "production" && config.AUTH_SELF_REGISTER === "true") {
    throw new Error(
      "AUTH_SELF_REGISTER=true is refused in production (accounts come from the IdP)",
    );
  }
  if (config.NODE_ENV === "production" && !config.API_PUBLIC_ORIGIN.startsWith("https://")) {
    throw new Error("API_PUBLIC_ORIGIN must be https in production (cookies are Secure)");
  }
  if (config.NODE_ENV !== "production" && !config.REVIEW_EXPORT_DIR) {
    config.REVIEW_EXPORT_DIR = resolve(process.cwd(), "../../../dataset/data/v3/review/incoming");
  }
  if (config.NODE_ENV === "production" && config.GRAPH_PARSER_MODE === "fixture") {
    throw new Error("GRAPH_PARSER_MODE=fixture is refused in production");
  }
  if (config.GRAPH_PARSER_MODE === "http" && !config.GRAPH_PARSER_URL) {
    throw new Error("GRAPH_PARSER_URL is required when GRAPH_PARSER_MODE=http");
  }
  return config;
}
