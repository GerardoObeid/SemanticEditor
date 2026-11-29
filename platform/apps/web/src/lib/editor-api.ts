import {
  endpoints,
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
};

export const authApi = {
  me: () => api.get<Profile>(endpoints.me),
  signInUrl: endpoints.signIn,
  logout: () => api.post<{ endSessionUrl: string }>(endpoints.logout),
  register: (input: { email: string; displayName: string }) =>
    api.post<{ ok: true }>(endpoints.register, input),
};

export const editorApi = {
  list: () => api.get<DocumentSummary[]>(endpoints.documents),
  create: (input: { title: string; text: string; source: "pasted" | "written" }) => api.post<DocumentSummary>(endpoints.documents, input),
  get: (id: string) => api.get<DocumentDetail>(endpoints.document.replace(":id", id)),
  update: (id: string, input: { title?: string; text?: string }) => api.put<DocumentDetail>(endpoints.document.replace(":id", id), input),
  remove: (id: string) => api.delete<void>(endpoints.document.replace(":id", id)),
  parse: (id: string, input: { sentenceIndexes?: number[] }) =>
    api.post<{ runId: string; detail: DocumentDetail }>(endpoints.parseDocument.replace(":id", id), input),
  trace: (documentId: string, runId: string) => api.get<ParseTrace>(endpoints.trace.replace(":id", documentId).replace(":runId", runId)),
  runs: (documentId: string) => api.get<Array<{ id: string; adapter: string; startedAt: string }>>(`${endpoints.documents}/${documentId}/runs`),
  prompts: (documentId: string) => api.get<PromptRecord[]>(endpoints.prompts.replace(":id", documentId)),
  createPrompt: (documentId: string, text: string) =>
    api.post<PromptRecord>(endpoints.prompts.replace(":id", documentId), { text }),
};

export const usersApi = {
  list: () => api.get<UserAdmin[]>(endpoints.users),
  create: (input: CreateUserInput) => api.post<UserAdmin>(endpoints.users, input),
  update: (id: string, input: UpdateUserInput) => api.put<UserAdmin>(endpoints.user.replace(":userId", id), input),
};
