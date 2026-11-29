// Runtime schemas shared by the API (validation) and the web (types).
// Database models are not HTTP contracts: these schemas describe what crosses the wire.
import { z } from "zod";

// --- permissions ---

// Deny-by-default: a user reaches a capability only through an explicit row.
export const PERMISSIONS = ["editor", "editor.debug", "users.manage"] as const;
export type Permission = (typeof PERMISSIONS)[number];

export const permissionSchema = z.enum(PERMISSIONS);

// --- session / profile ---

export const profileSchema = z.object({
  id: z.string().uuid(),
  email: z.string(),
  displayName: z.string(),
  permissions: z.array(permissionSchema),
  // The session-bound CSRF token; mutations must send it as X-CSRF-Token.
  csrfToken: z.string(),
});
export type Profile = z.infer<typeof profileSchema>;

// --- documents and graphs ---

export const graphNodeSchema = z.object({
  id: z.string(),
  label: z.string(), // concept or frame name, e.g. "launch-01", "BioGenix"
  kind: z.enum(["event", "entity", "concept", "attribute", "root"]),
  meta: z.record(z.string(), z.unknown()).optional(),
});
export type GraphNode = z.infer<typeof graphNodeSchema>;

export const graphEdgeSchema = z.object({
  from: z.string(),
  to: z.string(),
  role: z.string(), // e.g. :ARG0, :ARG1, :time
});
export type GraphEdge = z.infer<typeof graphEdgeSchema>;

export const sentenceGraphSchema = z.object({
  sentenceId: z.string().uuid(),
  sentenceIndex: z.number().int(),
  sentenceText: z.string(),
  status: z.enum(["parsed", "unavailable", "failed", "pending"]),
  parser: z.string().optional(),
  penman: z.string().optional(),
  nodes: z.array(graphNodeSchema).default([]),
  edges: z.array(graphEdgeSchema).default([]),
  error: z.string().optional(),
  parsedAt: z.string().datetime().optional(),
});
export type SentenceGraph = z.infer<typeof sentenceGraphSchema>;

export const documentSummarySchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  source: z.enum(["pasted", "written"]),
  sentenceCount: z.number().int(),
  wordCount: z.number().int(),
  createdAt: z.string().datetime(),
  updatedAt: z.string().datetime(),
});
export type DocumentSummary = z.infer<typeof documentSummarySchema>;

export const documentDetailSchema = documentSummarySchema.extend({
  text: z.string(),
  sentences: z.array(sentenceGraphSchema),
});
export type DocumentDetail = z.infer<typeof documentDetailSchema>;

// --- editor decisions (debug mode) ---

export const traceStepSchema = z.object({
  step: z.number().int(),
  stage: z.string(), // LOCATE | PLAN | EXECUTE | VERIFY | ...
  decision: z.string(),
  detail: z.record(z.string(), z.unknown()).default({}),
});
export type TraceStep = z.infer<typeof traceStepSchema>;

export const parseTraceSchema = z.object({
  documentId: z.string().uuid(),
  runId: z.string(),
  adapter: z.string(),
  startedAt: z.string().datetime(),
  steps: z.array(traceStepSchema),
});
export type ParseTrace = z.infer<typeof parseTraceSchema>;

// --- user administration (users.manage) ---

// An account exists before its first sign-in: registered from the landing page
// (no capabilities until granted) or provisioned with permissions by a manager.
export const userAdminSchema = z.object({
  id: z.string().uuid(),
  email: z.string(),
  displayName: z.string(),
  isDisabled: z.boolean(),
  permissions: z.array(permissionSchema),
  createdAt: z.string().datetime(),
});
export type UserAdmin = z.infer<typeof userAdminSchema>;

export const createUserSchema = z.object({
  email: z.string().trim().toLowerCase().email(),
  displayName: z.string().trim().min(1).max(120),
  permissions: z.array(permissionSchema).default([]),
});
export type CreateUserInput = z.infer<typeof createUserSchema>;

// Self-registration from the landing page: an account with no capabilities;
// a manager grants access afterwards.
export const registerSchema = z.object({
  email: z.string().trim().toLowerCase().email(),
  displayName: z.string().trim().min(1).max(120),
});
export type RegisterInput = z.infer<typeof registerSchema>;

// Permissions arrive as the full set; the change replaces every row.
export const updateUserSchema = z.object({
  displayName: z.string().trim().min(1).max(120).optional(),
  permissions: z.array(permissionSchema).optional(),
  isDisabled: z.boolean().optional(),
});
export type UpdateUserInput = z.infer<typeof updateUserSchema>;

// --- request payloads ---

export const createDocumentSchema = z.object({
  title: z.string().trim().min(1).max(300).default("Untitled"),
  text: z.string().max(100_000).default(""),
  source: z.enum(["pasted", "written"]).default("written"),
});
export type CreateDocumentInput = z.infer<typeof createDocumentSchema>;

export const updateDocumentSchema = z.object({
  title: z.string().trim().min(1).max(300).optional(),
  text: z.string().max(100_000).optional(),
});
export type UpdateDocumentInput = z.infer<typeof updateDocumentSchema>;

export const parseDocumentSchema = z.object({
  // Which sentences to (re)parse; empty means all.
  sentenceIndexes: z.array(z.number().int().min(0)).optional(),
});
export type ParseDocumentInput = z.infer<typeof parseDocumentSchema>;

// --- prompt bar (the editing-agent seam; the pipeline is not connected yet) ---

export const createPromptSchema = z.object({
  text: z.string().trim().min(1).max(2000),
});
export type CreatePromptInput = z.infer<typeof createPromptSchema>;

export const promptRecordSchema = z.object({
  id: z.string().uuid(),
  documentId: z.string().uuid(),
  text: z.string(),
  // received: stored for the future editing pipeline; it does nothing yet.
  status: z.enum(["received"]),
  createdAt: z.string().datetime(),
});
export type PromptRecord = z.infer<typeof promptRecordSchema>;

// --- endpoint descriptors (the one list of routes the web builds on) ---

export const endpoints = {
  signIn: "/api/auth/sign-in",
  callback: "/api/auth/callback",
  logout: "/api/auth/logout",
  me: "/api/auth/me",
  register: "/api/auth/register",
  documents: "/api/editor/documents",
  document: "/api/editor/documents/:id",
  parseDocument: "/api/editor/documents/:id/parse",
  trace: "/api/editor/documents/:id/traces/:runId",
  prompts: "/api/editor/documents/:id/prompts",
  users: "/api/users",
  user: "/api/users/:userId",
} as const;
