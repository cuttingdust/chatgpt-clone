import type { ToolCallStep } from "@/types/tool";

export type MessageRole = "user" | "assistant" | "system";
export type MessageStatus = "pending" | "streaming" | "completed" | "error" | "stopped";

export interface Citation {
  index: number;
  chunk_id: string;
  document_id: string;
  knowledge_base_id: string;
  page?: number | null;
  snippet: string;
  document_filename?: string | null;
}

export interface ChatAttachment {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: string;
  created_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  parent_id?: string | null;
  role: MessageRole;
  content: string;
  reasoning_content?: string | null;
  reasoning_tokens?: number | null;
  reasoning_duration_ms?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  model?: string | null;
  status: MessageStatus;
  citations?: Citation[] | null;
  tool_calls?: ToolCallStep[] | null;
  attachments?: ChatAttachment[] | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  model: string;
  system_prompt?: string | null;
  knowledge_base_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SendMessageRequest {
  content: string;
  parent_id?: string | null;
  model?: string | null;
  knowledge_base_id?: string | null;
  attachment_ids?: string[] | null;
}

export interface ChatDoneEvent {
  message_id: string;
  model: string;
  status: MessageStatus;
  usage?: {
    prompt_tokens?: number | null;
    completion_tokens?: number | null;
    total_tokens?: number | null;
  } | null;
  reasoning_duration_ms?: number | null;
  elapsed_ms?: number;
  error?: string;
}
