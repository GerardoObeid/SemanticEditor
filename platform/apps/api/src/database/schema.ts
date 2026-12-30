// Drizzle schema. Runtime role permissions: SELECT/INSERT/UPDATE/DELETE only;
// migrations run as the migration role, never as the application.
import { sql } from "drizzle-orm";
import {
  boolean,
  index,
  integer,
  jsonb,
  pgTable,
  text,
  timestamp,
  uniqueIndex,
  uuid,
} from "drizzle-orm/pg-core";

export const users = pgTable(
  "users",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    // OIDC proves (issuer, subject). Email is never an authorization key.
    oidcIssuer: text("oidc_issuer").notNull(),
    oidcSubject: text("oidc_subject").notNull(),
    email: text("email").notNull(),
    displayName: text("display_name").notNull(),
    isDisabled: boolean("is_disabled").notNull().default(false),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    uniqueIndex("users_issuer_subject_uq").on(t.oidcIssuer, t.oidcSubject),
    uniqueIndex("users_email_uq").on(t.email),
  ],
);

// Deny by default: a capability is reached only through an explicit row.
// There are no organizations: permissions belong to individual users.
export const userPermissions = pgTable(
  "user_permissions",
  {
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    permission: text("permission").notNull(),
    grantedAt: timestamp("granted_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("user_permissions_user_idx").on(t.userId)],
);

// Backend-managed sessions: the browser holds an opaque random token; the server
// stores its SHA-256 hash, a CSRF token, and the absolute expiration.
export const sessions = pgTable(
  "sessions",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    tokenHash: text("token_hash").notNull(),
    csrfToken: text("csrf_token").notNull(),
    // IdP id token of the sign-in that created this session: needed to end the
    // provider session on logout (rp-initiated logout with id_token_hint).
    idToken: text("id_token"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    lastSeenAt: timestamp("last_seen_at", { withTimezone: true }).notNull().defaultNow(),
    absoluteExpiresAt: timestamp("absolute_expires_at", { withTimezone: true }).notNull(),
    revokedAt: timestamp("revoked_at", { withTimezone: true }),
  },
  (t) => [
    uniqueIndex("sessions_token_hash_uq").on(t.tokenHash),
    index("sessions_user_idx").on(t.userId),
  ],
);

export const documents = pgTable(
  "documents",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    title: text("title").notNull(),
    source: text("source").notNull().default("written"), // pasted | written
    text: text("text").notNull().default(""),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("documents_user_idx").on(t.userId)],
);

export const sentences = pgTable(
  "sentences",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    documentId: uuid("document_id")
      .notNull()
      .references(() => documents.id, { onDelete: "cascade" }),
    idx: integer("idx").notNull(),
    text: text("text").notNull(),
  },
  (t) => [uniqueIndex("sentences_document_idx_uq").on(t.documentId, t.idx)],
);

// One graph per sentence. Nodes and edges are the visualization projection of
// the PENMAN graph; penman keeps the source form for the future model pipeline.
export const sentenceGraphs = pgTable("sentence_graphs", {
  sentenceId: uuid("sentence_id")
    .primaryKey()
    .references(() => sentences.id, { onDelete: "cascade" }),
  status: text("status").notNull(), // parsed | failed | unavailable
  parser: text("parser").notNull(),
  penman: text("penman"),
  nodes: jsonb("nodes")
    .notNull()
    .default(sql`'[]'::jsonb`),
  edges: jsonb("edges")
    .notNull()
    .default(sql`'[]'::jsonb`),
  // word alignment from the whole-document analysis: words = text.split(); node -> [first, last],
  // 1-based word positions, [0, 0] = no word
  words: jsonb("words")
    .notNull()
    .default(sql`'[]'::jsonb`),
  alignment: jsonb("alignment")
    .notNull()
    .default(sql`'{}'::jsonb`),
  error: text("error"),
  parsedAt: timestamp("parsed_at", { withTimezone: true }).notNull().defaultNow(),
});

// The document-level links of the last whole-document analysis: a PREDICTION from models trained
// on silver labels. One row per document, replaced by each new analysis.
export const documentAnalyses = pgTable("document_analyses", {
  documentId: uuid("document_id")
    .primaryKey()
    .references(() => documents.id, { onDelete: "cascade" }),
  analyzedAt: timestamp("analyzed_at", { withTimezone: true }).notNull().defaultNow(),
  annotation: jsonb("annotation").notNull(),
  problems: jsonb("problems")
    .notNull()
    .default(sql`'[]'::jsonb`),
  leftOut: jsonb("left_out")
    .notNull()
    .default(sql`'[]'::jsonb`),
  umrText: text("umr_text").notNull().default(""),
  seconds: text("seconds").notNull().default("0"),
});

// An account asks an administrator for a permission it lacks. One pending request
// per (account, permission); the decision keeps who decided and when.
export const accessRequests = pgTable(
  "access_requests",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    permission: text("permission").notNull(),
    reason: text("reason").notNull().default(""),
    status: text("status").notNull().default("pending"), // pending | approved | denied
    decisionNote: text("decision_note"),
    decidedById: uuid("decided_by_id").references(() => users.id, { onDelete: "set null" }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    decidedAt: timestamp("decided_at", { withTimezone: true }),
  },
  (t) => [
    index("access_requests_user_idx").on(t.userId),
    uniqueIndex("access_requests_one_pending_uq")
      .on(t.userId, t.permission)
      .where(sql`status = 'pending'`),
  ],
);

// Prompt bar: what the user asks the editing agent to do with the document.
// Structure only for now — the model pipeline will pick these up; nothing yet
// acts on a prompt.
export const documentPrompts = pgTable(
  "document_prompts",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    documentId: uuid("document_id")
      .notNull()
      .references(() => documents.id, { onDelete: "cascade" }),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    text: text("text").notNull(),
    status: text("status").notNull().default("received"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("document_prompts_document_idx").on(t.documentId)],
);

// Debug mode: the decisions the editor took during one parse run.
export const parseRuns = pgTable(
  "parse_runs",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    documentId: uuid("document_id")
      .notNull()
      .references(() => documents.id, { onDelete: "cascade" }),
    adapter: text("adapter").notNull(),
    startedAt: timestamp("started_at", { withTimezone: true }).notNull().defaultNow(),
    steps: jsonb("steps")
      .notNull()
      .default(sql`'[]'::jsonb`),
  },
  (t) => [index("parse_runs_document_idx").on(t.documentId)],
);

// Review comments: a person comments on one dataset sentence (what is wrong, where, and optionally
// a corrected graph). Nothing here edits the dataset: an administrator decides, then exports the
// accepted ones as a jsonl batch (see platform/docs/REVIEW.md). The sentence text and the md5 of
// the graph that was shown are kept, because a document id or a graph may change later.
export const reviewComments = pgTable(
  "review_comments",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    datasetVersion: text("dataset_version").notNull(), // v3/reviewed | v3/expansion | v2
    set: text("set").notNull(), // reviewed | model_output
    docId: text("doc_id").notNull(),
    sentenceId: text("sentence_id").notNull(), // d0007-s001
    sentenceText: text("sentence_text").notNull(),
    graphMd5: text("graph_md5"),
    errors: jsonb("errors")
      .notNull()
      .default(sql`'[]'::jsonb`), // [{kind, severity, rule?, what?, suggestedFrame?, target?}]
    comment: text("comment").notNull().default(""),
    proposedGraph: text("proposed_graph"),
    // the suspect this comment answers (review_suspects.id), when it came from the "To check" list
    suspectId: text("suspect_id"),
    status: text("status").notNull().default("open"), // open | accepted | rejected | applied
    decidedById: uuid("decided_by_id").references(() => users.id, { onDelete: "set null" }),
    decidedAt: timestamp("decided_at", { withTimezone: true }),
    decisionNote: text("decision_note"),
    exportedBatch: text("exported_batch"), // name of the jsonl batch that carried it out
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    index("review_comments_user_idx").on(t.userId),
    index("review_comments_sentence_idx").on(t.sentenceId),
    index("review_comments_status_idx").on(t.status),
    index("review_comments_suspect_idx").on(t.suspectId),
  ],
);

// The graph edits a person applied to a document, one row per step: what they asked, which changes
// they accepted, the hash of the document before and after, and the sentences that changed (before
// and after). `before` is a full snapshot of the document so a step can be undone; nothing else
// is needed to go back. A later step's undo also undoes the steps after it.
export const documentEdits = pgTable(
  "document_edits",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    documentId: uuid("document_id")
      .notNull()
      .references(() => documents.id, { onDelete: "cascade" }),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    prompt: text("prompt").notNull(),
    accepted: jsonb("accepted")
      .notNull()
      .default(sql`'[]'::jsonb`), // [{title, change, why}]
    hashBefore: text("hash_before").notNull(),
    hashAfter: text("hash_after").notNull(),
    before: jsonb("before").notNull(), // snapshot of the document before the step
    changes: jsonb("changes")
      .notNull()
      .default(sql`'[]'::jsonb`), // [{index, before: {text, penman}, after: {text, penman}}]
    warnings: jsonb("warnings")
      .notNull()
      .default(sql`'[]'::jsonb`),
    // updated_at of the document right after the step: if the text was edited by hand later, the
    // step can no longer be undone safely.
    docUpdatedAt: timestamp("doc_updated_at", { withTimezone: true }).notNull(),
    undoneAt: timestamp("undone_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("document_edits_document_idx").on(t.documentId)],
);

// The "To check" list: places where the data was found to be doubtful (a role two judges disagreed
// on, a sense still unset, a model judge's note, a number the graph misses), loaded from a file the
// dataset team produces (pnpm --filter @semproj/api queue:import <file>). They are suspects, not
// confirmed errors. `graph_md5` is the md5 of the sentence graph the suspect was raised on: if the
// graph has changed since, the suspect is outdated.
export const reviewSuspects = pgTable(
  "review_suspects",
  {
    id: text("id").primaryKey(),
    sentenceId: text("sentence_id").notNull(),
    docId: text("doc_id").notNull(),
    datasetVersion: text("dataset_version").notNull(),
    text: text("text").notNull(),
    graphMd5: text("graph_md5").notNull(),
    source: text("source").notNull(), // role_doubt | no_sense | blind_judge | missing_number | gold_review ...
    kind: text("kind").notNull(), // one of the review kinds
    severity: text("severity"),
    what: text("what").notNull(),
    targets: jsonb("targets")
      .notNull()
      .default(sql`'[]'::jsonb`),
    suggestions: jsonb("suggestions")
      .notNull()
      .default(sql`'[]'::jsonb`),
    opinions: jsonb("opinions")
      .notNull()
      .default(sql`'[]'::jsonb`),
    proposals: jsonb("proposals")
      .notNull()
      .default(sql`'[]'::jsonb`), // [{by, graph}]
    evidence: text("evidence"),
    heldBecause: text("held_because"),
    priority: integer("priority").notNull().default(1),
    importedAt: timestamp("imported_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    index("review_suspects_sentence_idx").on(t.sentenceId),
    index("review_suspects_priority_idx").on(t.priority),
  ],
);

// "It is fine as it is": one decision per person and suspect, tied to the graph it was made on.
export const suspectDecisions = pgTable(
  "suspect_decisions",
  {
    id: uuid("id")
      .primaryKey()
      .default(sql`gen_random_uuid()`),
    suspectId: text("suspect_id").notNull(),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    graphMd5: text("graph_md5").notNull(),
    decision: text("decision").notNull(), // ok
    exportedBatch: text("exported_batch"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    uniqueIndex("suspect_decisions_one_uq").on(t.suspectId, t.userId, t.graphMd5),
    index("suspect_decisions_suspect_idx").on(t.suspectId),
  ],
);
