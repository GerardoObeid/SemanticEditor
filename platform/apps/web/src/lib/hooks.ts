import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { authApi, editorApi, queryKeys, usersApi } from "../lib/editor-api";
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
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.prompts(documentId ?? "") }),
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
