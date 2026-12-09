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
  if (config.NODE_ENV === "production" && config.GRAPH_PARSER_MODE === "fixture") {
    throw new Error("GRAPH_PARSER_MODE=fixture is refused in production");
  }
  if (config.GRAPH_PARSER_MODE === "http" && !config.GRAPH_PARSER_URL) {
    throw new Error("GRAPH_PARSER_URL is required when GRAPH_PARSER_MODE=http");
  }
  return config;
}
