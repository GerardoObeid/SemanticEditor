// Runtime schemas shared by the API (validation) and the web (types).
// Database models are not HTTP contracts: these schemas describe what crosses the wire.
import { z } from "zod";

// --- permissions ---

// Deny-by-default: a user reaches a capability only through an explicit row.
export const PERMISSIONS = ["editor", "editor.debug", "users.manage", "developer"] as const;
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
  // from the whole-document analysis: words = text.split(); node -> [first, last], 1-based, [0, 0] = no word
  words: z.array(z.string()).default([]),
  alignment: z.record(z.string(), z.array(z.number())).default({}),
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
  // the stored document-level links of the last analysis (a prediction), or null
  analysis: z
    .lazy(() => storedAnalysisSchema)
    .nullable()
    .default(null),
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
  datasetDocuments: "/api/dataset/documents",
  datasetDocument: "/api/dataset/documents/:id",
  datasetGuidelines: "/api/dataset/guidelines",
  documentAnalysis: "/api/editor/documents/:id/analysis",
  documentPreview: "/api/editor/documents/:id/preview",
  accessRequests: "/api/access-requests",
  accessRequestsMine: "/api/access-requests/mine",
  accessRequestDecision: "/api/access-requests/:id/decision",
} as const;

// --- dataset construction (read-only bundle of our documents; see platform/tools) ---

export const datasetAlignmentSchema = z.object({
  node: z.string(),
  start: z.number().int(), // 1-based word position; 0 = the node has no word
  end: z.number().int(),
  words: z.string(),
});
export type DatasetAlignment = z.infer<typeof datasetAlignmentSchema>;

export const datasetSentenceSchema = z.object({
  rawText: z.string().optional(), // the original text, when tokenization changed `text`
  index: z.number().int(),
  uid: z.string(),
  text: z.string(),
  tier: z.enum(["gold", "silver"]).nullable(), // training sentences carry a tier; new ones do not
  valid: z.boolean().optional(),
  penman: z.string().nullable(),
  nodes: z.array(graphNodeSchema),
  edges: z.array(graphEdgeSchema),
  alignments: z.array(datasetAlignmentSchema).nullable(), // null: not computed for this set
});
export type DatasetSentence = z.infer<typeof datasetSentenceSchema>;

export const datasetDocLevelSchema = z.object({
  silver: z.boolean(),
  model: z.string().nullable(),
  annotation: z.record(z.string(), z.unknown()),
});
export type DatasetDocLevel = z.infer<typeof datasetDocLevelSchema>;

export const datasetDocumentSummarySchema = z.object({
  id: z.string(),
  stage: z.enum(["training", "new"]),
  split: z.enum(["train", "dev", "test"]).nullable(),
  domain: z.string().nullable(),
  source: z.string().nullable(),
  sentenceCount: z.number().int(),
  hasDocLevel: z.boolean(),
});
export type DatasetDocumentSummary = z.infer<typeof datasetDocumentSummarySchema>;

export const datasetDocumentSchema = datasetDocumentSummarySchema.extend({
  sentences: z.array(datasetSentenceSchema),
  docLevel: datasetDocLevelSchema.nullable(),
});
export type DatasetDocument = z.infer<typeof datasetDocumentSchema>;

export const datasetStageSchema = z.object({
  id: z.enum(["training", "new"]),
  label: z.string(),
  documents: z.number().int(),
  note: z.string(),
});
export type DatasetStage = z.infer<typeof datasetStageSchema>;

export const datasetCatalogSchema = z.object({
  generatedAt: z.string(),
  stages: z.array(datasetStageSchema),
  documents: z.array(datasetDocumentSummarySchema),
});
export type DatasetCatalog = z.infer<typeof datasetCatalogSchema>;

// --- guidelines (our annotation guidelines, with the UMR 0.9 sections they cite; see platform/tools) ---

const guidelineSpanSchema = z.discriminatedUnion("t", [
  z.object({ t: z.literal("text"), v: z.string() }),
  z.object({ t: z.literal("b"), v: z.string() }),
  z.object({ t: z.literal("code"), v: z.string() }),
  z.object({
    t: z.literal("ref"),
    k: z.enum(["umr", "dep", "plus"]), // UMR 0.9 section, our departure id, or "UMR plus a clarification"
    id: z.string().nullable(),
    label: z.string(),
    note: z.string().nullable(),
  }),
]);
export type GuidelineSpan = z.infer<typeof guidelineSpanSchema>;

const guidelineBlockSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("p"), spans: z.array(guidelineSpanSchema) }),
  z.object({ type: z.literal("h3"), title: z.string() }),
  z.object({
    type: z.literal("list"),
    items: z.array(
      z.object({
        id: z.string().nullable(), // rule id (N1, C4, DL2...) when the item is a rule
        checks: z.array(z.string()), // V, T, E, J
        spans: z.array(guidelineSpanSchema),
      }),
    ),
  }),
  z.object({
    type: z.literal("table"),
    head: z.array(z.array(guidelineSpanSchema)),
    rows: z.array(
      z.object({ anchor: z.string().nullable(), cells: z.array(z.array(guidelineSpanSchema)) }),
    ),
  }),
]);
export type GuidelineBlock = z.infer<typeof guidelineBlockSchema>;

export const guidelinesSchema = z.object({
  title: z.string(),
  sections: z.array(
    z.object({ id: z.string(), title: z.string(), blocks: z.array(guidelineBlockSchema) }),
  ),
  originals: z.record(
    z.string(),
    z.object({ title: z.string(), text: z.string() }), // UMR 0.9 section number -> title and excerpt
  ),
});
export type Guidelines = z.infer<typeof guidelinesSchema>;

// --- access requests: an account asks an administrator for a permission it lacks ---

// users.manage is never requested: administrators grant it directly.
export const REQUESTABLE_PERMISSIONS = ["editor", "editor.debug", "developer"] as const;
export const requestablePermissionSchema = z.enum(REQUESTABLE_PERMISSIONS);
export type RequestablePermission = z.infer<typeof requestablePermissionSchema>;

export const accessRequestCreateSchema = z.object({
  permission: requestablePermissionSchema,
  reason: z.string().trim().max(500),
});
export type AccessRequestCreate = z.infer<typeof accessRequestCreateSchema>;

export const accessRequestDecisionSchema = z.object({
  decision: z.enum(["approve", "deny"]),
  note: z.string().trim().max(500).optional(),
});
export type AccessRequestDecision = z.infer<typeof accessRequestDecisionSchema>;

export const accessRequestSchema = z.object({
  id: z.string(),
  userId: z.string(),
  email: z.string(),
  displayName: z.string(),
  permission: z.string(),
  reason: z.string(),
  status: z.enum(["pending", "approved", "denied"]),
  decisionNote: z.string().nullable(),
  createdAt: z.string(),
  decidedAt: z.string().nullable(),
});
export type AccessRequest = z.infer<typeof accessRequestSchema>;

// An account edits its own display name; identity and email stay with the provider.
export const updateMeSchema = z.object({
  displayName: z.string().trim().min(1).max(80),
});
export type UpdateMeInput = z.infer<typeof updateMeSchema>;

// --- whole-document analysis (POST /parse_document of the model service) ---
// Sentence graphs with word alignments, plus document-level links. The links come from a model
// trained on silver labels: they are always a PREDICTION, never gold, and never stored.

export const documentAnalysisSentenceSchema = z.object({
  n: z.number().int(),
  text: z.string(),
  penman: z.string(),
  nodes: z.array(graphNodeSchema),
  edges: z.array(graphEdgeSchema),
  valid: z.boolean(),
  gateIssues: z.array(z.string()),
  words: z.array(z.string()), // text.split(); punctuation stays attached
  alignment: z.record(z.string(), z.array(z.number())), // node variable -> [first, last] word
});
export type DocumentAnalysisSentence = z.infer<typeof documentAnalysisSentenceSchema>;

export const documentAnalysisSchema = z.object({
  prediction: z.literal(true),
  sentences: z.array(documentAnalysisSentenceSchema),
  annotation: z.object({
    // "event happens <rel> other"
    temporal: z.array(z.object({ event: z.string(), rel: z.string(), other: z.string() })),
    modal: z.array(
      z.object({
        source: z.string(), // "author" or a variable
        strength: z.string(), // full-affirmative, partial-negative, ...
        event: z.string(),
      }),
    ),
    coref: z.array(z.array(z.string())), // one chain = one entity
    sameEvent: z.array(z.array(z.string())), // one chain = one event
    relations: z.array(
      z.object({ rel: z.string(), from: z.string(), to: z.string(), cue: z.string() }),
    ),
  }),
  problems: z.array(z.string()),
  leftOut: z.array(z.number().int()), // sentence numbers with no valid graph
  umrTxt: z.string(),
  seconds: z.number(),
});
export type DocumentAnalysis = z.infer<typeof documentAnalysisSchema>;

// The document-level part of an analysis as stored with the document; always a prediction.
export const storedAnalysisSchema = z.object({
  prediction: z.literal(true),
  analyzedAt: z.string(),
  annotation: documentAnalysisSchema.shape.annotation,
  problems: z.array(z.string()),
  leftOut: z.array(z.number().int()),
  umrText: z.string(),
  seconds: z.number(),
});
export type StoredAnalysis = z.infer<typeof storedAnalysisSchema>;

// Body of POST /documents/:id/analysis. Re-analysing a document that already has graphs or
// links replaces them, so the caller must confirm it.
export const analyzeDocumentSchema = z.object({
  confirm: z.boolean().optional(),
});
export type AnalyzeDocumentInput = z.infer<typeof analyzeDocumentSchema>;

// --- read-only edit preview (POST /preview of the editor service; nothing is applied or stored) ---

export const previewEditSchema = z.object({
  prompt: z.string().trim().min(1).max(2000),
  // Optional explicit arguments for a tool: the editor service previews them directly.
  operations: z
    .array(
      z.object({
        tool: z.string(),
        index: z.number().int().min(0),
        node: z.string().optional(),
        args: z.record(z.string(), z.unknown()).optional(),
      }),
    )
    .optional(),
});
export type PreviewEditInput = z.infer<typeof previewEditSchema>;

// The answer as the editor service gives it (snake_case kept, as the editor documents it).
// applied is always false: a preview never changes the document.
export const editPreviewSchema = z.object({
  prompt: z.string(),
  doc_id: z.string().nullable().optional(),
  applied: z.literal(false),
  has_links: z.boolean(),
  notes: z.array(z.string()),
  edits: z.array(z.record(z.string(), z.unknown())),
  operation_previews: z.array(z.record(z.string(), z.unknown())),
});
export type EditPreview = z.infer<typeof editPreviewSchema>;
