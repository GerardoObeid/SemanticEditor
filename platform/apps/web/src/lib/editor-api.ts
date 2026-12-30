import {
  endpoints,
  type UpdateMeInput,
  type AccessRequest,
  type AccessRequestCreate,
  type AccessRequestDecision,
  type DatasetCatalog,
  type DatasetDocumentSummary,
  type DatasetStats,
  type ApplyEditsInput,
  type ApplyEditsResult,
  type EditRecord,
  type FrameLookup,
  type GateInput,
  type GateResult,
  type SuspectList,
  type CreateReviewComment,
  type ReviewComment,
  type ReviewDecision,
  type ReviewExportResult,
  type StoredAnalysis,
  type EditPreview,
  type PreviewEditInput,
  type DatasetDocument,
  type Guidelines,
  type CreateUserInput,
  type DocumentDetail,
  type DocumentSummary,
  type ParseTrace,
  type Profile,
  type PromptRecord,
  type UpdateUserInput,
  type UserAdmin,
} from "@semproj/contracts";
import { api } from "./api";

export const queryKeys = {
  me: ["me"] as const,
  documents: ["documents"] as const,
  document: (id: string) => ["documents", id] as const,
  prompts: (documentId: string) => ["prompts", documentId] as const,
  trace: (documentId: string, runId: string) => ["trace", documentId, runId] as const,
  runs: (documentId: string) => ["runs", documentId] as const,
  users: ["users"] as const,
  dataset: ["dataset"] as const,
  datasetDocument: (id: string) => ["dataset", id] as const,
  datasetExpansion: ["dataset", "expansion"] as const,
  datasetStats: ["dataset", "stats"] as const,
  review: ["review"] as const,
  suspects: ["review", "suspects"] as const,
  editHistory: (documentId: string) => ["edit-history", documentId] as const,
  frames: (lemma: string, text: string) => ["frames", lemma, text] as const,
  guidelines: ["guidelines"] as const,
  accessMine: ["access", "mine"] as const,
  accessAll: ["access", "all"] as const,
};

export const authApi = {
  me: () => api.get<Profile>(endpoints.me),
  updateMe: (input: UpdateMeInput) => api.put<{ displayName: string }>(endpoints.me, input),
  signInUrl: endpoints.signIn,
  logout: () => api.post<{ endSessionUrl: string }>(endpoints.logout),
  options: () => api.get<{ selfRegister: boolean }>(endpoints.authOptions),
  register: (input: { email: string; displayName: string }) =>
    api.post<{ ok: true }>(endpoints.register, input),
};

export const editorApi = {
  list: () => api.get<DocumentSummary[]>(endpoints.documents),
  create: (input: { title: string; text: string; source: "pasted" | "written" }) =>
    api.post<DocumentSummary>(endpoints.documents, input),
  get: (id: string) => api.get<DocumentDetail>(endpoints.document.replace(":id", id)),
  update: (id: string, input: { title?: string; text?: string }) =>
    api.put<DocumentDetail>(endpoints.document.replace(":id", id), input),
  remove: (id: string) => api.delete<void>(endpoints.document.replace(":id", id)),
  // Read-only preview of a prompt: nothing is applied or stored.
  preview: (id: string, input: PreviewEditInput) =>
    api.post<EditPreview>(endpoints.documentPreview.replace(":id", id), input),
  // Only what the person accepted is applied; every step is kept in the history.
  applyEdits: (id: string, input: ApplyEditsInput) =>
    api.post<ApplyEditsResult>(endpoints.documentEdits.replace(":id", id), input),
  editHistory: (id: string) => api.get<EditRecord[]>(endpoints.documentEdits.replace(":id", id)),
  undoEdit: (id: string, editId: string) =>
    api.post<EditRecord[]>(
      endpoints.documentEditUndo.replace(":id", id).replace(":editId", editId),
    ),
  // Whole-document analysis: stores graphs, word alignments and document-level links (a prediction).
  analyze: (id: string, input: { confirm?: boolean }) =>
    api.post<StoredAnalysis>(endpoints.documentAnalysis.replace(":id", id), input),
  parse: (id: string, input: { sentenceIndexes?: number[] }) =>
    api.post<{ runId: string; detail: DocumentDetail }>(
      endpoints.parseDocument.replace(":id", id),
      input,
    ),
  trace: (documentId: string, runId: string) =>
    api.get<ParseTrace>(endpoints.trace.replace(":id", documentId).replace(":runId", runId)),
  runs: (documentId: string) =>
    api.get<Array<{ id: string; adapter: string; startedAt: string }>>(
      `${endpoints.documents}/${documentId}/runs`,
    ),
  prompts: (documentId: string) =>
    api.get<PromptRecord[]>(endpoints.prompts.replace(":id", documentId)),
  createPrompt: (documentId: string, text: string) =>
    api.post<PromptRecord>(endpoints.prompts.replace(":id", documentId), { text }),
};

export const usersApi = {
  list: () => api.get<UserAdmin[]>(endpoints.users),
  create: (input: CreateUserInput) => api.post<UserAdmin>(endpoints.users, input),
  update: (id: string, input: UpdateUserInput) =>
    api.put<UserAdmin>(endpoints.user.replace(":userId", id), input),
};

export const accessApi = {
  mine: () => api.get<AccessRequest[]>(endpoints.accessRequestsMine),
  list: () => api.get<AccessRequest[]>(endpoints.accessRequests),
  create: (input: AccessRequestCreate) => api.post<AccessRequest>(endpoints.accessRequests, input),
  decide: (id: string, input: AccessRequestDecision) =>
    api.post<AccessRequest>(endpoints.accessRequestDecision.replace(":id", id), input),
};

export const datasetApi = {
  catalog: () => api.get<DatasetCatalog>(endpoints.datasetDocuments),
  document: (id: string) => api.get<DatasetDocument>(endpoints.datasetDocument.replace(":id", id)),
  guidelines: () => api.get<Guidelines>(endpoints.datasetGuidelines),
  expansion: () => api.get<{ documents: DatasetDocumentSummary[] }>(endpoints.datasetExpansion),
  stats: () => api.get<DatasetStats>(endpoints.datasetStats),
};

export const reviewApi = {
  create: (input: CreateReviewComment) => api.post<ReviewComment>(endpoints.reviewComments, input),
  mine: (sentenceId?: string) =>
    api.get<ReviewComment[]>(
      sentenceId
        ? `${endpoints.reviewComments}?sentenceId=${encodeURIComponent(sentenceId)}`
        : endpoints.reviewComments,
    ),
  remove: (id: string) => api.delete<void>(endpoints.reviewComment.replace(":id", id)),
  all: (status?: string) =>
    api.get<ReviewComment[]>(
      status
        ? `${endpoints.reviewAdminComments}?status=${encodeURIComponent(status)}`
        : endpoints.reviewAdminComments,
    ),
  decide: (id: string, input: ReviewDecision) =>
    api.post<ReviewComment>(endpoints.reviewAdminDecision.replace(":id", id), input),
  exportAccepted: () => api.post<ReviewExportResult>(endpoints.reviewAdminExport),
  // The "To check" list, "it is fine" answers, and the project gate on a graph.
  suspects: (priority = 1) =>
    api.get<SuspectList>(`${endpoints.reviewSuspects}?priority=${priority}`),
  suspectOk: (id: string) =>
    api.post<void>(endpoints.reviewSuspectDecision.replace(":id", encodeURIComponent(id)), {
      decision: "ok",
    }),
  undoSuspectOk: (id: string) =>
    api.delete<void>(endpoints.reviewSuspectDecision.replace(":id", encodeURIComponent(id))),
  gate: (input: GateInput) => api.post<GateResult>(endpoints.reviewGate, input),
};

export const framesApi = {
  lookup: (params: { lemma?: string; text?: string; k?: number }) => {
    const query = new URLSearchParams();
    if (params.lemma) query.set("lemma", params.lemma);
    if (params.text) query.set("text", params.text);
    if (params.k) query.set("k", String(params.k));
    return api.get<FrameLookup>(`${endpoints.frames}?${query}`);
  },
};
