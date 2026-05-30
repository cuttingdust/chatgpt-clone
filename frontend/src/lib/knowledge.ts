import { apiFetch } from "@/lib/api-client";
import type { KnowledgeBase } from "@/types/knowledge";

export async function listKnowledgeBases(token: string): Promise<KnowledgeBase[]> {
  return apiFetch<KnowledgeBase[]>("/api/v1/knowledge-bases", {}, token);
}

export async function deleteKnowledgeBase(
  token: string,
  kbId: string,
): Promise<void> {
  await apiFetch<void>(
    `/api/v1/knowledge-bases/${kbId}`,
    { method: "DELETE" },
    token,
  );
}

export async function fetchKnowledgeBase(
  token: string,
  kbId: string,
): Promise<KnowledgeBase> {
  return apiFetch<KnowledgeBase>(`/api/v1/knowledge-bases/${kbId}`, {}, token);
}
