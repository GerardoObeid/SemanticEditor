import type {
  ApplyEditsInput,
  CreateReviewComment,
  GateInput,
  PreviewEditInput,
  ReviewDecision,
} from "@semproj/contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  accessApi,
  authApi,
  datasetApi,
  editorApi,
  framesApi,
  queryKeys,
  reviewApi,
  usersApi,
} from "../lib/editor-api";
import { ApiError, setCsrfToken } from "../lib/api";

export function useProfile() {
  const query = useQuery({
    queryKey: queryKeys.me,
    queryFn: async () => {
      try {
        const profile = await authApi.me();
        return profile;
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 60_000,
  });
  return query;
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => authApi.logout(),
    onSuccess: ({ endSessionUrl }) => {
      // Deterministic state reset: flip the profile to signed-out now, drop
      // every cached query, clear the CSRF token, then leave for the IdP so
      // its own session ends too (full page load on return).
      setCsrfToken(null);
      queryClient.setQueryData(queryKeys.me, null);
      queryClient.removeQueries({ type: "inactive" });
      window.location.href = endSessionUrl;
    },
    retry: false,
  });
}

export function useDocuments() {
  return useQuery({ queryKey: queryKeys.documents, queryFn: () => editorApi.list() });
}

export function useDocument(id: string | null) {
  return useQuery({
    queryKey: queryKeys.document(id ?? ""),
    queryFn: () => editorApi.get(id!),
    enabled: id !== null,
  });
}

export function useCreateDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: editorApi.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.documents }),
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => editorApi.remove(id),
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: queryKeys.document(id) });
      return queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

export function useUpdateDocument(id: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { title?: string; text?: string }) => editorApi.update(id!, input),
    onSuccess: (detail) => {
      queryClient.setQueryData(queryKeys.document(id ?? ""), detail);
      queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

export function usePreviewEdit(id: string | null) {
  return useMutation({
    mutationFn: (input: PreviewEditInput) => editorApi.preview(id!, input),
    retry: false,
  });
}

export function useAnalyzeDocument(id: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { confirm?: boolean }) => editorApi.analyze(id!, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.document(id ?? "") }),
    retry: false,
  });
}

export function useParseDocument(id: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { sentenceIndexes?: number[] }) => editorApi.parse(id!, input),
    onSuccess: ({ runId, detail }) => {
      queryClient.setQueryData(queryKeys.document(id ?? ""), detail);
      queryClient.invalidateQueries({ queryKey: queryKeys.runs(id ?? "") });
      // remember the last run id for the debug panel
      setLastRunId(id ?? "", runId);
    },
    // mutations never retry automatically
    retry: false,
  });
}

export function useRuns(documentId: string | null) {
  return useQuery({
    queryKey: queryKeys.runs(documentId ?? ""),
    queryFn: () => editorApi.runs(documentId!),
    enabled: documentId !== null,
  });
}

export function useTrace(documentId: string | null, runId: string | null) {
  return useQuery({
    queryKey: queryKeys.trace(documentId ?? "", runId ?? ""),
    queryFn: () => editorApi.trace(documentId!, runId!),
    enabled: documentId !== null && runId !== null,
  });
}

export function useUsers() {
  return useQuery({ queryKey: queryKeys.users, queryFn: usersApi.list });
}

export function useUpdateMyName() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.updateMe,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.me }),
    retry: false,
  });
}

export function useMyAccessRequests() {
  return useQuery({ queryKey: queryKeys.accessMine, queryFn: accessApi.mine });
}

// Only administrators (users.manage) may read every request; pass enabled=false otherwise.
export function useAccessRequests(enabled: boolean) {
  return useQuery({ queryKey: queryKeys.accessAll, queryFn: accessApi.list, enabled });
}

export function useCreateAccessRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: accessApi.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.accessMine }),
    retry: false,
  });
}

export function useDecideAccessRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Parameters<typeof accessApi.decide>[1] }) =>
      accessApi.decide(id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.accessAll }),
    retry: false,
  });
}

export function useCreateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: usersApi.create,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.users }),
    retry: false,
  });
}

export function useUpdateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Parameters<typeof usersApi.update>[1] }) =>
      usersApi.update(id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.users }),
    retry: false,
  });
}

export function usePrompts(documentId: string | null) {
  return useQuery({
    queryKey: queryKeys.prompts(documentId ?? ""),
    queryFn: () => editorApi.prompts(documentId!),
    enabled: documentId !== null,
  });
}

export function useCreatePrompt(documentId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (text: string) => editorApi.createPrompt(documentId!, text),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.prompts(documentId ?? "") }),
    retry: false,
  });
}

const LAST_RUN_KEY = "semproj-last-run";

export function setLastRunId(documentId: string, runId: string) {
  sessionStorage.setItem(LAST_RUN_KEY, JSON.stringify({ documentId, runId }));
}

export function getLastRunId(documentId: string): string | null {
  try {
    const raw = sessionStorage.getItem(LAST_RUN_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { documentId: string; runId: string };
    return parsed.documentId === documentId ? parsed.runId : null;
  } catch {
    return null;
  }
}

export function useDatasetCatalog() {
  return useQuery({
    queryKey: queryKeys.dataset,
    queryFn: datasetApi.catalog,
    staleTime: 5 * 60_000,
  });
}

export function useDatasetExpansion() {
  return useQuery({
    queryKey: queryKeys.datasetExpansion,
    queryFn: datasetApi.expansion,
    staleTime: 5 * 60_000,
  });
}

export function useDatasetStats() {
  return useQuery({
    queryKey: queryKeys.datasetStats,
    queryFn: datasetApi.stats,
    staleTime: 5 * 60_000,
  });
}

export function useDatasetGuidelines() {
  return useQuery({
    queryKey: queryKeys.guidelines,
    queryFn: datasetApi.guidelines,
    staleTime: 60 * 60_000,
  });
}

export function useDatasetDocument(id: string | null) {
  return useQuery({
    queryKey: queryKeys.datasetDocument(id ?? ""),
    queryFn: () => datasetApi.document(id!),
    enabled: id !== null,
    staleTime: 5 * 60_000,
  });
}

// PropBank frames for a lemma and/or a free text; off until there is something to look up.
export function useFrames(lemma: string, text: string) {
  return useQuery({
    queryKey: queryKeys.frames(lemma, text),
    queryFn: () => framesApi.lookup({ lemma: lemma || undefined, text: text || undefined, k: 6 }),
    enabled: Boolean(lemma || text),
    staleTime: 10 * 60_000,
  });
}

// Review comments. `mine` lists the signed-in reviewer's own; `all` and the decisions are for the
// administrator.
export function useMyReviewComments(sentenceId?: string) {
  return useQuery({
    queryKey: [...queryKeys.review, "mine", sentenceId ?? "all"],
    queryFn: () => reviewApi.mine(sentenceId),
  });
}

export function useAllReviewComments(status: string, enabled: boolean) {
  return useQuery({
    queryKey: [...queryKeys.review, "all", status],
    queryFn: () => reviewApi.all(status || undefined),
    enabled,
  });
}

export function useCreateReviewComment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateReviewComment) => reviewApi.create(input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.review }),
  });
}

export function useDeleteReviewComment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => reviewApi.remove(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.review }),
  });
}

export function useDecideReviewComment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (v: { id: string; input: ReviewDecision }) => reviewApi.decide(v.id, v.input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.review }),
  });
}

export function useExportReviewComments() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => reviewApi.exportAccepted(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.review }),
  });
}

// Applying accepted changes, the history of those steps, and going back to an earlier step.
export function useApplyEdits(documentId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: ApplyEditsInput) => editorApi.applyEdits(documentId!, input),
    retry: false,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.document(documentId!) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.editHistory(documentId!) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

export function useEditHistory(documentId: string | null) {
  return useQuery({
    queryKey: queryKeys.editHistory(documentId ?? ""),
    queryFn: () => editorApi.editHistory(documentId!),
    enabled: documentId !== null,
  });
}

export function useUndoEdit(documentId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (editId: string) => editorApi.undoEdit(documentId!, editId),
    retry: false,
    onSuccess: (history) => {
      queryClient.setQueryData(queryKeys.editHistory(documentId!), history);
      void queryClient.invalidateQueries({ queryKey: queryKeys.document(documentId!) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}

// The "To check" list, "it is fine" answers, and the gate that every graph passes before it is sent.
export function useSuspects() {
  return useQuery({
    queryKey: queryKeys.suspects,
    queryFn: () => reviewApi.suspects(1),
    staleTime: 60_000,
  });
}

export function useSuspectOk() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => reviewApi.suspectOk(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.suspects }),
  });
}

export function useUndoSuspectOk() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => reviewApi.undoSuspectOk(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.suspects }),
  });
}

export function useGate() {
  return useMutation({
    mutationFn: (input: GateInput) => reviewApi.gate(input),
    retry: false,
  });
}
