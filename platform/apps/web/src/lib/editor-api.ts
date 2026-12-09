import {
  endpoints,
  type UpdateMeInput,
  type AccessRequest,
  type AccessRequestCreate,
  type AccessRequestDecision,
  type DatasetCatalog,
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
  guidelines: ["guidelines"] as const,
  accessMine: ["access", "mine"] as const,
  accessAll: ["access", "all"] as const,
};

export const authApi = {
  me: () => api.get<Profile>(endpoints.me),
  updateMe: (input: UpdateMeInput) => api.put<{ displayName: string }>(endpoints.me, input),
  signInUrl: endpoints.signIn,
  logout: () => api.post<{ endSessionUrl: string }>(endpoints.logout),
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
};
