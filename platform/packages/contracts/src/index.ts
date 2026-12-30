// Runtime schemas shared by the API (validation) and the web (types).
// Database models are not HTTP contracts: these schemas describe what crosses the wire.
import { z } from "zod";

// --- permissions ---

// Deny-by-default: a user reaches a capability only through an explicit row.
export const PERMISSIONS = [
  "editor",
  "editor.debug",
  "users.manage",
  "developer",
  "review", // write review comments on dataset sentences
  "review.admin", // see every comment, decide on them, export them
] as const;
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
  authOptions: "/api/auth/options",
  documents: "/api/editor/documents",
  document: "/api/editor/documents/:id",
  parseDocument: "/api/editor/documents/:id/parse",
  trace: "/api/editor/documents/:id/traces/:runId",
  prompts: "/api/editor/documents/:id/prompts",
  users: "/api/users",
  user: "/api/users/:userId",
  datasetDocuments: "/api/dataset/documents",
  datasetDocument: "/api/dataset/documents/:id",
  datasetExpansion: "/api/dataset/expansion",
  datasetStats: "/api/dataset/stats",
  frames: "/api/frames",
  reviewComments: "/api/review/comments",
  reviewComment: "/api/review/comments/:id",
  reviewAdminComments: "/api/review/admin/comments",
  reviewAdminDecision: "/api/review/admin/comments/:id/decision",
  reviewAdminExport: "/api/review/admin/export",
  reviewSuspects: "/api/review/suspects",
  reviewSuspectDecision: "/api/review/suspects/:id/decision",
  reviewGate: "/api/review/gate",
  datasetGuidelines: "/api/dataset/guidelines",
  documentAnalysis: "/api/editor/documents/:id/analysis",
  documentPreview: "/api/editor/documents/:id/preview",
  documentEdits: "/api/editor/documents/:id/edits",
  documentEditUndo: "/api/editor/documents/:id/edits/:editId/undo",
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
  tokens: z.array(z.string()).nullable().optional(), // the words the alignment positions count (1-based)
  index: z.number().int(),
  uid: z.string(),
  text: z.string(),
  tier: z.enum(["gold", "silver"]).nullable(), // training sentences carry a tier; new ones do not
  valid: z.boolean().optional(),
  penman: z.string().nullable(),
  nodes: z.array(graphNodeSchema),
  edges: z.array(graphEdgeSchema),
  alignments: z.array(datasetAlignmentSchema).nullable(), // null: not computed for this set
  // Model-output sentences only: what the checks found, and how the graph was decoded.
  issues: z.array(z.string()).optional(), // hard issues of the v2 gate
  flags: z.array(z.string()).optional(), // soft flags of the v2 gate
  decoder: z.string().nullable().optional(), // vllm or hf_fallback
  unaligned: z.number().int().optional(), // graph nodes with no word
  graphSource: z.string().nullable().optional(), // set when rules or agents changed the model's graph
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
  // reviewed: the 200 documents checked by people; model: expansion output, NOT reviewed
  origin: z.enum(["reviewed", "model"]).default("reviewed"),
  group: z.string().nullable().optional(),
  licence: z.string().nullable().optional(),
  phase: z.string().nullable().optional(),
  problems: z.array(z.string()).optional(), // validator notes on the document-level links
  leftOut: z.array(z.number().int()).optional(), // sentences with no valid graph, left out of the graph
  issueSentences: z.number().int().optional(),
  invalidSentences: z.number().int().optional(),
});
export type DatasetDocumentSummary = z.infer<typeof datasetDocumentSummarySchema>;

// Where a document comes from and under which licence it is released here (ATTRIBUTION.jsonl).
export const datasetAttributionSchema = z.object({
  originalWork: z.string().nullable(),
  credit: z.string().nullable(),
  contentLicence: z.string().nullable(),
  licenceUrl: z.string().nullable(),
  url: z.string().nullable(),
  title: z.string().nullable().optional(), // arXiv documents only
  releaseLicence: z.string().nullable(),
  changes: z.string().nullable().optional(),
});
export type DatasetAttribution = z.infer<typeof datasetAttributionSchema>;

export const datasetDocumentSchema = datasetDocumentSummarySchema.extend({
  attribution: datasetAttributionSchema.nullable().optional(),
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
export const REQUESTABLE_PERMISSIONS = ["editor", "editor.debug", "developer", "review"] as const;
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
  document_hash: z.string().optional(), // sent back with the accepted changes
  insert_order: z.array(z.tuple([z.number().int(), z.number().int()])).optional(),
  edits: z.array(z.record(z.string(), z.unknown())),
  operation_previews: z.array(z.record(z.string(), z.unknown())),
});
export type EditPreview = z.infer<typeof editPreviewSchema>;

// Figures of one set, counted by the bundle builder from the files.
export const datasetSetFiguresSchema = z.object({
  documents: z.number().int(),
  sentences: z.number().int(),
  validGraphs: z.number().int(),
  nodes: z.number().int(),
  alignedNodes: z.number().int(),
  links: z.record(z.string(), z.number().int()),
  groups: z.record(z.string(), z.number().int()),
  groupSentences: z.record(z.string(), z.number().int()), // sentences per source group
  sentencesWithIssues: z.number().int().nullable(), // null: the reviewed set has no gate record
  issueTypes: z.record(z.string(), z.number().int()).optional(),
  flagTypes: z.record(z.string(), z.number().int()).optional(),
  fallbackDecoder: z.number().int().optional(),
  documentsWithProblems: z.number().int().optional(),
  documentsWithLeftOut: z.number().int().optional(),
});
export type DatasetSetFigures = z.infer<typeof datasetSetFiguresSchema>;

export const datasetStatsSchema = z.object({
  generatedAt: z.string(),
  reviewed: datasetSetFiguresSchema,
  model: datasetSetFiguresSchema,
});
export type DatasetStats = z.infer<typeof datasetStatsSchema>;

// PropBank frames for checking a node's sense and roles: read-only reference data.
export const frameSchema = z.object({
  id: z.string(), // roleset, e.g. "check-01"
  lemma: z.string().nullable().optional(),
  name: z.string().nullable().optional(),
  roles: z.record(z.string(), z.string()),
  aliases: z.array(z.string()),
  score: z.number().optional(), // semantic matches only
});
export type Frame = z.infer<typeof frameSchema>;
export const frameLookupSchema = z.object({
  candidates: z.array(frameSchema), // rolesets listed for the lemma
  semantic: z.array(frameSchema), // nearest rolesets to the text
});
export type FrameLookup = z.infer<typeof frameLookupSchema>;

// --- review comments: people comment on dataset sentences; nothing here edits the dataset ---
// The comments live in the platform database. An administrator decides on them and exports
// the accepted ones as a jsonl batch that the dataset side reads (see platform/docs/REVIEW.md).

export const DATASET_VERSIONS = ["v3/reviewed", "v3/expansion", "v2"] as const;
export const REVIEW_STATUSES = ["open", "accepted", "rejected", "applied"] as const;
export type ReviewStatus = (typeof REVIEW_STATUSES)[number];

// What is wrong. The first ten are the kinds of the blind judge; the last three are ours.
export const REVIEW_ERROR_KINDS = [
  { kind: "sense", label: "Sense or frame" },
  { kind: "role", label: "Numbered role" },
  { kind: "noncore", label: "Non-core relation" },
  { kind: "missing", label: "Something is missing" },
  { kind: "extra", label: "Something is extra" },
  { kind: "structure", label: "Structure" },
  { kind: "aspect_modal", label: "Aspect or modal" },
  { kind: "neg_num_date", label: "Negation, number or date" },
  { kind: "entity", label: "Name or entity" },
  { kind: "other", label: "Other" },
  { kind: "alignment", label: "Word alignment" },
  { kind: "doc_coref", label: "Document level (temporal, modal, coreference)" },
  { kind: "text", label: "Source sentence damaged or badly split" },
] as const;
export const reviewErrorKindSchema = z.enum(
  REVIEW_ERROR_KINDS.map((k) => k.kind) as [string, ...string[]],
);

// What a mark points at. A node is identified by variable, concept and word span, not by the
// variable alone: a later revision may rename variables.
export const reviewTargetSchema = z.object({
  type: z.enum(["node", "edge", "alignment", "doc"]),
  var: z.string().max(40).optional(),
  concept: z.string().max(120).optional(),
  role: z.string().max(60).optional(),
  targetVar: z.string().max(40).optional(),
  tokens: z.tuple([z.number().int().min(0), z.number().int().min(0)]).optional(),
});
export type ReviewTarget = z.infer<typeof reviewTargetSchema>;

export const reviewErrorSchema = z.object({
  kind: reviewErrorKindSchema,
  severity: z.enum(["major", "minor"]),
  rule: z.string().trim().max(20).optional(), // a guideline id, e.g. C11
  what: z.string().trim().max(300).optional(),
  suggestedFrame: z.string().trim().max(60).optional(), // for kind "sense": e.g. check-08
  target: reviewTargetSchema.optional(),
});
export type ReviewError = z.infer<typeof reviewErrorSchema>;

export const createReviewCommentSchema = z.object({
  datasetVersion: z.enum(DATASET_VERSIONS),
  set: z.enum(["reviewed", "model_output"]),
  docId: z.string().trim().min(1).max(40),
  sentenceId: z.string().trim().min(1).max(60), // sent_id / uid, e.g. d0007-s001
  sentenceText: z.string().max(4000), // kept: a document id may be replaced later
  graph: z.string().max(60000).nullable(), // the PENMAN as it was shown (its md5 is stored)
  errors: z.array(reviewErrorSchema).max(30),
  comment: z.string().trim().max(4000),
  proposedGraph: z.string().trim().max(60000).nullable().optional(),
  suspectId: z.string().max(80).optional(), // the "To check" suspect this comment answers
});
export type CreateReviewComment = z.infer<typeof createReviewCommentSchema>;

export const reviewCommentSchema = z.object({
  id: z.string(),
  user: z.object({ id: z.string(), email: z.string(), displayName: z.string() }),
  createdAt: z.string(),
  datasetVersion: z.string(),
  set: z.string(),
  docId: z.string(),
  sentenceId: z.string(),
  sentenceText: z.string(),
  graphMd5: z.string().nullable(),
  errors: z.array(reviewErrorSchema),
  comment: z.string(),
  proposedGraph: z.string().nullable(),
  suspectId: z.string().nullable().optional(),
  status: z.enum(REVIEW_STATUSES),
  admin: z
    .object({
      email: z.string().nullable(),
      decidedAt: z.string().nullable(),
      note: z.string().nullable(),
    })
    .nullable(),
  exportedBatch: z.string().nullable(),
});
export type ReviewComment = z.infer<typeof reviewCommentSchema>;

export const reviewDecisionSchema = z.object({
  decision: z.enum(["accept", "reject"]),
  note: z.string().trim().max(500).optional(),
});
export type ReviewDecision = z.infer<typeof reviewDecisionSchema>;

export const reviewExportResultSchema = z.object({
  batch: z.string(),
  count: z.number().int(),
  file: z.string().nullable(), // where it was written; null when no directory is configured
  content: z.string(), // the jsonl, so the page can offer it as a download
});
export type ReviewExportResult = z.infer<typeof reviewExportResultSchema>;

// --- applying the changes a person accepted, and the history of those steps ---

// What the preview says about one change, in plain words (`summary` of a preview item).
export const editSummarySchema = z.object({
  title: z.string(),
  change: z.string(),
  why: z.string(),
});
export type EditSummary = z.infer<typeof editSummarySchema>;

// An accepted change of the words or the graph of one sentence, as the preview sent it.
export const acceptedChangeSchema = z.object({
  index: z.number().int().min(0),
  op: z.record(z.string(), z.unknown()),
  text_patches: z.array(z.record(z.string(), z.unknown())).optional(),
  summary: editSummarySchema.optional(),
});
export type AcceptedChange = z.infer<typeof acceptedChangeSchema>;

// An accepted new sentence (preview item of kind "insert").
export const acceptedInsertionSchema = z.object({
  op: z.object({ after: z.number().int().min(-1) }).passthrough(),
  after: z.object({ text: z.string().min(1).max(2000) }).passthrough(),
  summary: editSummarySchema.optional(),
});
export type AcceptedInsertion = z.infer<typeof acceptedInsertionSchema>;

// POST /documents/:id/edits. Only what the person accepted is sent; `insertions` come in the
// preview's insert_order so that no position moves under another. The hash is the preview's
// `document_hash`: the call fails with 409 if the document is no longer the one that was previewed.
export const applyEditsSchema = z.object({
  prompt: z.string().trim().min(1).max(2000),
  documentHash: z.string().min(1).max(64),
  accepted: z.array(acceptedChangeSchema).max(100),
  insertions: z.array(acceptedInsertionSchema).max(50),
});
export type ApplyEditsInput = z.infer<typeof applyEditsSchema>;

export const editRecordSchema = z.object({
  id: z.string().uuid(),
  prompt: z.string(),
  createdAt: z.string(),
  hashBefore: z.string(),
  hashAfter: z.string(),
  accepted: z.array(editSummarySchema),
  // the sentences that changed, with their graph before and after
  changes: z.array(
    z.object({
      index: z.number().int(),
      before: z.object({ text: z.string().nullable(), penman: z.string().nullable() }),
      after: z.object({ text: z.string().nullable(), penman: z.string().nullable() }),
    }),
  ),
  warnings: z.array(z.string()),
  undone: z.boolean(),
});
export type EditRecord = z.infer<typeof editRecordSchema>;

export const applyEditsResultSchema = z.object({
  edit: editRecordSchema,
  review: z.array(z.record(z.string(), z.unknown())), // sentences to read again after the change
});
export type ApplyEditsResult = z.infer<typeof applyEditsResultSchema>;

// --- the "To check" list: suspects found in the data, to confirm, correct or dismiss ---
// They are opinions of models and rules, not confirmed errors: "it is fine as it is" is as valid an
// answer as a fix. Nothing is written to the dataset; a fix is a normal review comment.

export const suspectSchema = z.object({
  id: z.string(),
  sentenceId: z.string(),
  docId: z.string(),
  datasetVersion: z.string(),
  text: z.string(),
  source: z.string(), // role_doubt | no_sense | blind_judge | missing_number | gold_review ...
  kind: z.string(),
  severity: z.string().nullable(),
  what: z.string(), // the question, in words
  targets: z.array(z.record(z.string(), z.unknown())),
  suggestions: z.array(z.record(z.string(), z.unknown())), // {action: set_frame|set_role, ...}
  opinions: z.array(z.record(z.string(), z.unknown())), // {by, decision: fix|ok|unsure, why}
  proposals: z.array(z.object({ by: z.string(), graph: z.string() })), // whole graphs that passed the gate
  evidence: z.string().nullable(),
  heldBecause: z.string().nullable(),
  priority: z.number().int(),
  // open: nobody of yours decided; decided: you answered; outdated: the graph changed since
  state: z.enum(["open", "decided", "outdated"]),
  myAnswer: z.enum(["ok", "fixed"]).nullable(),
  currentGraph: z.string().nullable(),
  tokens: z.array(z.string()).nullable(), // the words target token positions count (1-based)
});
export type Suspect = z.infer<typeof suspectSchema>;

export const suspectListSchema = z.object({
  items: z.array(suspectSchema),
  counts: z.object({
    total: z.number().int(),
    open: z.number().int(),
    decided: z.number().int(),
    outdated: z.number().int(),
    bySource: z.record(z.string(), z.number().int()),
  }),
});
export type SuspectList = z.infer<typeof suspectListSchema>;

export const suspectDecisionSchema = z.object({ decision: z.literal("ok") });
export type SuspectDecision = z.infer<typeof suspectDecisionSchema>;

// The project gate on a graph that would replace another one (dataset/code/v2 check_v2).
export const gateInputSchema = z.object({
  oldGraph: z.string().max(60000),
  newGraph: z.string().max(60000),
  text: z.string().max(4000).optional(),
  // with the document and the sentence, the answer also lists the document-level links that name a
  // node the new graph no longer has
  docId: z.string().max(40).optional(),
});
export type GateInput = z.infer<typeof gateInputSchema>;
export const gateResultSchema = z.object({
  ok: z.boolean(),
  reason: z.string().nullable(), // why it cannot replace the old graph, in the gate's words
  issues: z.array(z.string()), // gate codes of the new graph
  already: z.array(z.string()), // codes the old graph already had
  warnings: z.array(z.string()),
  removedVariables: z.array(z.string()), // nodes of the old graph that the new one lacks
  lostLinks: z.array(z.object({ variable: z.string(), links: z.array(z.string()) })),
});
export type GateResult = z.infer<typeof gateResultSchema>;
