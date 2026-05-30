export type KnowledgeBaseStatus = "ready" | "processing" | "empty";

export type DocumentStatus = "pending" | "processing" | "ready" | "error";

export interface KnowledgeBase {
  id: string;
  name: string;
  description?: string | null;
  document_count: number;
  chunk_count: number;
  status: KnowledgeBaseStatus;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeBaseCreate {
  name: string;
  description?: string | null;
}

export interface DocumentPresignResponse {
  document_id: string;
  object_key: string;
  upload_url: string;
  method: string;
  expires_in: number;
}

export interface Document {
  id: string;
  knowledge_base_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  chunk_count: number;
  status: DocumentStatus;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDownloadInfo {
  download_url: string;
  filename: string;
  content_type: string;
  expires_in: number;
  viewable: boolean;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  knowledge_base_id: string;
  chunk_index: number;
  content: string;
  token_count: number;
  page_number?: number | null;
  created_at: string;
}
