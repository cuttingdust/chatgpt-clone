import { http, HttpResponse, delay } from "msw";
import type { Citation, Conversation, Message } from "@/types/chat";
import type { User } from "@/types/auth";
import type { Document, DocumentChunk, KnowledgeBase } from "@/types/knowledge";

const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const MOCK_ADMIN: User = {
  id: "user-admin-001",
  email: "admin@test.local",
  role: "super_admin",
};

interface MockAdminUserRow {
  id: string;
  email: string;
  role: User["role"];
  is_active: boolean;
  avatar_url?: string | null;
  created_at: string;
  last_login_at?: string | null;
}

const mockAdminUsers: MockAdminUserRow[] = [
  {
    id: MOCK_ADMIN.id,
    email: MOCK_ADMIN.email,
    role: "super_admin",
    is_active: true,
    created_at: "2026-01-01T00:00:00.000Z",
    last_login_at: new Date().toISOString(),
  },
  {
    id: "user-alice-001",
    email: "alice@example.com",
    role: "user",
    is_active: true,
    created_at: "2026-02-01T00:00:00.000Z",
    last_login_at: null,
  },
  {
    id: "user-bob-002",
    email: "bob@example.com",
    role: "user",
    is_active: false,
    created_at: "2026-03-01T00:00:00.000Z",
    last_login_at: null,
  },
];

const mockAdminModels = [
  {
    id: "deepseek/deepseek-v4-flash",
    label: "DeepSeek V4 Flash",
    provider: "deepseek",
    supports_reasoning: true,
    supports_vision: false,
    context_window: 1048576,
    description: "DeepSeek V4 高速版，支持思考/非思考双模式。",
    available: true,
    mock: true,
    enabled: true,
  },
  {
    id: "deepseek/deepseek-v4-pro",
    label: "DeepSeek V4 Pro",
    provider: "deepseek",
    supports_reasoning: true,
    supports_vision: false,
    context_window: 1048576,
    description: "DeepSeek V4 旗舰版，适合复杂推理、代码与 Agent。",
    available: true,
    mock: true,
    enabled: true,
  },
  {
    id: "mimo/mimo-v2.5",
    label: "小米 MiMo V2.5",
    provider: "mimo",
    supports_reasoning: true,
    supports_vision: true,
    context_window: 262144,
    description: "小米多模态模型，支持图片理解、推理、代码与 Agent。",
    available: true,
    mock: true,
    enabled: true,
  },
  {
    id: "openai/gpt-4o-mini",
    label: "GPT-4o mini",
    provider: "openai",
    supports_reasoning: false,
    supports_vision: true,
    context_window: 128000,
    description: "OpenAI 性价比之选。",
    available: true,
    mock: true,
    enabled: true,
  },
];

const mockDisabledModelIds = new Set<string>();

interface MockApiKeyRow {
  id: string;
  user_id: string;
  name: string;
  key_prefix: string;
  is_active: boolean;
  created_at: string;
  last_used_at: string | null;
}

const mockApiKeys: MockApiKeyRow[] = [];

const mockProviders = [
  {
    id: "deepseek",
    label: "Deepseek",
    key_configured: true,
    key_hint: "••••••••ab12",
    base_url: "https://api.deepseek.com/v1",
  },
  {
    id: "mimo",
    label: "Mimo",
    key_configured: true,
    key_hint: "••••••••cd34",
    base_url: "https://opencode.ai/zen/go/v1",
  },
  {
    id: "openai",
    label: "Openai",
    key_configured: false,
    key_hint: null,
    base_url: "https://api.openai.com/v1",
  },
  {
    id: "anthropic",
    label: "Anthropic",
    key_configured: false,
    key_hint: null,
    base_url: null,
  },
  {
    id: "dashscope",
    label: "Dashscope",
    key_configured: false,
    key_hint: null,
    base_url: null,
  },
];

const conversations: Conversation[] = [
  {
    id: "conv-1",
    title: "什么是 RAG？",
    model: "deepseek/deepseek-v4-flash",
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  },
];

const messagesByConv: Record<string, Message[]> = { "conv-1": [] };

const knowledgeBases: KnowledgeBase[] = [
  {
    id: "kb-demo-001",
    name: "产品 FAQ",
    description: "常见产品问题与解答，用于客服场景 RAG 演示。",
    document_count: 3,
    chunk_count: 42,
    status: "ready",
    created_at: new Date(Date.now() - 86400000 * 3).toISOString(),
    updated_at: new Date(Date.now() - 3600000).toISOString(),
  },
  {
    id: "kb-demo-002",
    name: "技术白皮书",
    description: "架构与设计文档摘要。",
    document_count: 0,
    chunk_count: 0,
    status: "empty",
    created_at: new Date(Date.now() - 86400000).toISOString(),
    updated_at: new Date(Date.now() - 86400000).toISOString(),
  },
];

const documentsByKb: Record<string, Document[]> = {};
const chunksByDoc: Record<string, DocumentChunk[]> = {};
const mockDocStorage: Record<string, { body: string; contentType: string }> = {};
const docObjectKeys: Record<string, string> = {};

const DEMO_DOC_ID = "doc-demo-faq-001";
documentsByKb["kb-demo-001"] = [
  {
    id: DEMO_DOC_ID,
    knowledge_base_id: "kb-demo-001",
    filename: "product-faq.txt",
    content_type: "text/plain",
    size_bytes: 2048,
    chunk_count: 2,
    status: "ready",
    created_at: new Date(Date.now() - 86400000).toISOString(),
    updated_at: new Date(Date.now() - 3600000).toISOString(),
  },
];
chunksByDoc[DEMO_DOC_ID] = [
  {
    id: "chunk-demo-001",
    document_id: DEMO_DOC_ID,
    knowledge_base_id: "kb-demo-001",
    chunk_index: 0,
    content:
      "RAG（Retrieval-Augmented Generation）先从知识库检索相关文档片段，再注入 Prompt 让大模型基于真实资料回答。",
    token_count: 48,
    page_number: 1,
    created_at: new Date().toISOString(),
  },
  {
    id: "chunk-demo-002",
    document_id: DEMO_DOC_ID,
    knowledge_base_id: "kb-demo-001",
    chunk_index: 1,
    content: "上传 PDF 或文本后系统会切片并向量化，对话中选择知识库即可在回答中看到引用角标。",
    token_count: 42,
    page_number: 2,
    created_at: new Date().toISOString(),
  },
];

function mockCitationsForKb(kbId: string): Citation[] {
  const docs = documentsByKb[kbId] ?? [];
  const citations: Citation[] = [];
  let index = 1;
  for (const doc of docs) {
    for (const chunk of (chunksByDoc[doc.id] ?? []).slice(0, 2)) {
      citations.push({
        index,
        chunk_id: chunk.id,
        document_id: doc.id,
        knowledge_base_id: kbId,
        page: chunk.page_number,
        snippet:
          chunk.content.length > 220 ? `${chunk.content.slice(0, 220).trim()}…` : chunk.content,
        document_filename: doc.filename,
      });
      index += 1;
      if (citations.length >= 2) return citations;
    }
  }
  return citations;
}

function touchKbFromDocs(kbId: string) {
  const kb = knowledgeBases.find((k) => k.id === kbId);
  const docs = documentsByKb[kbId] ?? [];
  if (!kb) return;
  kb.document_count = docs.length;
  kb.chunk_count = docs.reduce((n, d) => n + (d.chunk_count ?? 0), 0);
  const processing = docs.some((d) => d.status === "processing");
  kb.status = docs.length === 0 ? "empty" : processing ? "processing" : "ready";
  kb.updated_at = new Date().toISOString();
}

function sse(event: string, data: unknown): string {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
}

const uploadedAvatars = new Set<string>();

export const handlers = [
  http.get(`${API}/health/live`, () =>
    HttpResponse.json({ status: "ok", checked_at: new Date().toISOString() }),
  ),

  http.post(`${API}/api/v1/uploads/avatar/presign`, async ({ request }) => {
    const body = (await request.json()) as {
      filename: string;
      content_type: string;
      size_bytes: number;
    };
    if (!["image/jpeg", "image/png", "image/webp"].includes(body.content_type)) {
      return HttpResponse.json(
        { detail: `Unsupported content_type ${body.content_type}` },
        { status: 400 },
      );
    }
    if (body.size_bytes <= 0 || body.size_bytes > 2 * 1024 * 1024) {
      return HttpResponse.json(
        { detail: "size out of range" },
        { status: 400 },
      );
    }
    const key = `avatars/${MOCK_ADMIN.id}/mock_${Date.now()}_${body.filename}`;
    return HttpResponse.json({
      object_key: key,
      upload_url: `${API}/__mock_minio_put/${encodeURIComponent(key)}`,
      method: "PUT",
      expires_in: 600,
      public_url: `${API}/__mock_minio/${key}`,
    });
  }),

  http.put(`${API}/__mock_minio_put/:key*`, async ({ params }) => {
    uploadedAvatars.add(decodeURIComponent(params.key as string));
    return new HttpResponse(null, { status: 200 });
  }),

  http.post(`${API}/api/v1/uploads/avatar/confirm`, async ({ request }) => {
    const body = (await request.json()) as { object_key: string };
    if (!body.object_key.startsWith(`avatars/${MOCK_ADMIN.id}/`)) {
      return HttpResponse.json(
        { detail: "object_key does not belong to current user" },
        { status: 403 },
      );
    }
    if (!uploadedAvatars.has(body.object_key)) {
      return HttpResponse.json(
        { detail: "Upload not found on storage" },
        { status: 400 },
      );
    }
    return HttpResponse.json({
      avatar_url: `${API}/__mock_minio/${body.object_key}`,
    });
  }),
  http.get(`${API}/health/summary`, () =>
    HttpResponse.json({
      status: "degraded",
      version: "0.0.1-mock",
      env: "mock",
      checked_at: new Date().toISOString(),
      checks: {
        db: { status: "ok", latency_ms: 3 },
        redis: { status: "ok", latency_ms: 1 },
        "llm:deepseek": { status: "ok", latency_ms: 120 },
        vector: { status: "ok", latency_ms: 8 },
        embedding: { status: "degraded", detail: "Using mock embeddings (no provider key)" },
      },
    }),
  ),

  http.post(`${API}/api/v1/auth/login`, async ({ request }) => {
    const body = (await request.json()) as { email: string; password: string };
    if (body.email === "admin@test.local" && body.password === "Admin@123456") {
      return HttpResponse.json({
        access_token: "mock-access-token",
        refresh_token: "mock-refresh-token",
        token_type: "bearer",
        user: MOCK_ADMIN,
      });
    }
    return HttpResponse.json({ detail: "邮箱或密码错误" }, { status: 401 });
  }),

  http.post(`${API}/api/v1/auth/register`, async ({ request }) => {
    const body = (await request.json()) as { email: string; password: string };
    return HttpResponse.json(
      {
        access_token: "mock-access-token-new",
        refresh_token: "mock-refresh-token-new",
        token_type: "bearer",
        user: { id: "user-new", email: body.email, role: "user" },
      },
      { status: 201 },
    );
  }),

  http.post(`${API}/api/v1/auth/refresh`, async ({ request }) => {
    const body = (await request.json()) as { refresh_token: string };
    if (body.refresh_token?.startsWith("mock-refresh-token")) {
      return HttpResponse.json({
        access_token: `mock-access-token-refreshed-${Date.now()}`,
        token_type: "bearer",
      });
    }
    return HttpResponse.json({ detail: "Invalid refresh token" }, { status: 401 });
  }),

  http.get(`${API}/api/v1/auth/me`, ({ request }) => {
    const auth = request.headers.get("Authorization");
    if (!auth?.startsWith("Bearer ")) {
      return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
    }
    return HttpResponse.json(MOCK_ADMIN);
  }),

  http.get(`${API}/api/v1/models`, () =>
    HttpResponse.json({
      default: "deepseek/deepseek-v4-flash",
      models: [
        {
          id: "deepseek/deepseek-v4-flash",
          label: "DeepSeek V4 Flash",
          provider: "deepseek",
          supports_reasoning: true,
          supports_vision: false,
          context_window: 1048576,
          description: "DeepSeek V4 高速版，支持思考/非思考双模式。",
          available: true,
          mock: true,
        },
        {
          id: "deepseek/deepseek-v4-pro",
          label: "DeepSeek V4 Pro",
          provider: "deepseek",
          supports_reasoning: true,
          supports_vision: false,
          context_window: 1048576,
          description: "DeepSeek V4 旗舰版，适合复杂推理、代码与 Agent。",
          available: true,
          mock: true,
        },
        {
          id: "mimo/mimo-v2.5",
          label: "小米 MiMo V2.5",
          provider: "mimo",
          supports_reasoning: true,
          supports_vision: true,
          context_window: 262144,
          description: "小米多模态模型，支持图片理解、推理、代码与 Agent。",
          available: true,
          mock: true,
        },
        {
          id: "openai/gpt-4o-mini",
          label: "GPT-4o mini",
          provider: "openai",
          supports_reasoning: false,
          supports_vision: true,
          context_window: 128000,
          description: "OpenAI 性价比之选。",
          available: true,
          mock: true,
        },
      ],
    }),
  ),

  http.get(`${API}/api/v1/knowledge-bases`, () => HttpResponse.json(knowledgeBases)),

  http.get(`${API}/api/v1/knowledge-bases/:id`, ({ params }) => {
    const kb = knowledgeBases.find((k) => k.id === params.id);
    if (!kb) return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    return HttpResponse.json(kb);
  }),

  http.delete(`${API}/api/v1/knowledge-bases/:id`, ({ params }) => {
    const id = params.id as string;
    const idx = knowledgeBases.findIndex((k) => k.id === id);
    if (idx === -1) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    for (const doc of documentsByKb[id] ?? []) {
      const key = docObjectKeys[doc.id];
      if (key) delete mockDocStorage[key];
      delete docObjectKeys[doc.id];
    }
    delete documentsByKb[id];
    knowledgeBases.splice(idx, 1);
    return new HttpResponse(null, { status: 204 });
  }),

  http.post(`${API}/api/v1/knowledge-bases`, async ({ request }) => {
    const body = (await request.json()) as { name: string; description?: string | null };
    const now = new Date().toISOString();
    const kb: KnowledgeBase = {
      id: `kb-${Date.now()}`,
      name: body.name,
      description: body.description ?? null,
      document_count: 0,
      chunk_count: 0,
      status: "empty",
      created_at: now,
      updated_at: now,
    };
    knowledgeBases.unshift(kb);
    return HttpResponse.json(kb, { status: 201 });
  }),

  http.get(`${API}/api/v1/knowledge-bases/:kbId/documents`, ({ params }) => {
    const kbId = params.kbId as string;
    if (!knowledgeBases.find((k) => k.id === kbId)) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    return HttpResponse.json(documentsByKb[kbId] ?? []);
  }),

  http.post(`${API}/api/v1/knowledge-bases/:kbId/documents/presign`, async ({ params, request }) => {
    const kbId = params.kbId as string;
    if (!knowledgeBases.find((k) => k.id === kbId)) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    const body = (await request.json()) as {
      filename: string;
      content_type: string;
      size_bytes: number;
    };
    const documentId = `doc-${Date.now()}`;
    const objectKey = `knowledge/${kbId}/${documentId}/${body.filename}`;
    return HttpResponse.json({
      document_id: documentId,
      object_key: objectKey,
      upload_url: `${API}/mock-storage/${objectKey}`,
      method: "PUT",
      expires_in: 900,
    });
  }),

  http.put(`${API}/mock-storage/*`, async ({ request }) => {
    const url = new URL(request.url);
    const key = decodeURIComponent(url.pathname.replace(/^\/mock-storage\//, ""));
    const body = await request.text();
    mockDocStorage[key] = {
      body: body || "# Mock document\n\nUploaded in MSW mock mode.",
      contentType: request.headers.get("Content-Type") ?? "text/plain",
    };
    return new HttpResponse(null, { status: 200 });
  }),

  http.get(`${API}/mock-storage/*`, ({ request }) => {
    const url = new URL(request.url);
    const key = decodeURIComponent(url.pathname.replace(/^\/mock-storage\//, ""));
    const stored = mockDocStorage[key];
    if (!stored) {
      return HttpResponse.json({ detail: "Not found" }, { status: 404 });
    }
    return new HttpResponse(stored.body, {
      headers: { "Content-Type": stored.contentType },
    });
  }),

  http.post(`${API}/api/v1/knowledge-bases/:kbId/documents/confirm`, async ({ params, request }) => {
    const kbId = params.kbId as string;
    const kb = knowledgeBases.find((k) => k.id === kbId);
    if (!kb) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    const body = (await request.json()) as {
      document_id: string;
      object_key: string;
      filename: string;
      content_type: string;
      size_bytes: number;
    };
    const now = new Date().toISOString();
    const doc: Document = {
      id: body.document_id,
      knowledge_base_id: kbId,
      filename: body.filename,
      content_type: body.content_type,
      size_bytes: body.size_bytes,
      chunk_count: 0,
      status: "processing",
      error_message: null,
      created_at: now,
      updated_at: now,
    };
    if (!documentsByKb[kbId]) documentsByKb[kbId] = [];
    documentsByKb[kbId].unshift(doc);
    docObjectKeys[body.document_id] = body.object_key;
    if (!mockDocStorage[body.object_key]) {
      mockDocStorage[body.object_key] = {
        body: `# ${body.filename}\n\nMock document content for preview/download.`,
        contentType: body.content_type,
      };
    }
    touchKbFromDocs(kbId);

    setTimeout(() => {
      doc.status = "ready";
      doc.chunk_count = Math.max(3, Math.floor(body.size_bytes / 800));
      doc.updated_at = new Date().toISOString();
      const count = doc.chunk_count;
      chunksByDoc[doc.id] = Array.from({ length: count }, (_, i) => ({
        id: `chunk-${doc.id}-${i}`,
        document_id: doc.id,
        knowledge_base_id: kbId,
        chunk_index: i,
        content: `# 切片 ${i + 1}\n\n来自 ${body.filename} 的 mock 文本片段，用于预览 RAG 切片效果。`,
        token_count: 24 + i,
        page_number: body.content_type === "application/pdf" ? i + 1 : null,
        created_at: new Date().toISOString(),
      }));
      touchKbFromDocs(kbId);
    }, 2000);

    return HttpResponse.json(doc, { status: 201 });
  }),

  http.delete(`${API}/api/v1/knowledge-bases/:kbId/documents/:docId`, ({ params }) => {
    const kbId = params.kbId as string;
    const docId = params.docId as string;
    if (!knowledgeBases.find((k) => k.id === kbId)) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    const docs = documentsByKb[kbId] ?? [];
    const idx = docs.findIndex((d) => d.id === docId);
    if (idx === -1) {
      return HttpResponse.json({ detail: "Document not found" }, { status: 404 });
    }
    docs.splice(idx, 1);
    const key = docObjectKeys[docId];
    if (key) delete mockDocStorage[key];
    delete docObjectKeys[docId];
    delete chunksByDoc[docId];
    touchKbFromDocs(kbId);
    return new HttpResponse(null, { status: 204 });
  }),

  http.get(`${API}/api/v1/knowledge-bases/:kbId/documents/:docId/download`, ({ params }) => {
    const kbId = params.kbId as string;
    const docId = params.docId as string;
    if (!knowledgeBases.find((k) => k.id === kbId)) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    const doc = (documentsByKb[kbId] ?? []).find((d) => d.id === docId);
    if (!doc) {
      return HttpResponse.json({ detail: "Document not found" }, { status: 404 });
    }
    const objectKey = docObjectKeys[docId];
    if (!objectKey || !mockDocStorage[objectKey]) {
      return HttpResponse.json({ detail: "File not found in storage" }, { status: 404 });
    }
    const viewable =
      doc.content_type === "application/pdf" || doc.content_type.startsWith("text/");
    return HttpResponse.json({
      download_url: `${API}/mock-storage/${objectKey}`,
      filename: doc.filename,
      content_type: doc.content_type,
      expires_in: 900,
      viewable,
    });
  }),

  http.get(`${API}/api/v1/knowledge-bases/:kbId/documents/:docId/content`, ({ params, request }) => {
    const kbId = params.kbId as string;
    const docId = params.docId as string;
    if (!knowledgeBases.find((k) => k.id === kbId)) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    const doc = (documentsByKb[kbId] ?? []).find((d) => d.id === docId);
    if (!doc) {
      return HttpResponse.json({ detail: "Document not found" }, { status: 404 });
    }
    const objectKey = docObjectKeys[docId];
    const stored = objectKey ? mockDocStorage[objectKey] : undefined;
    if (!stored) {
      return HttpResponse.json({ detail: "File not found in storage" }, { status: 404 });
    }
    const inline = new URL(request.url).searchParams.get("inline") === "true";
    const disposition = inline ? "inline" : "attachment";
    return new HttpResponse(stored.body, {
      headers: {
        "Content-Type": stored.contentType,
        "Content-Disposition": `${disposition}; filename="${doc.filename}"`,
      },
    });
  }),

  http.get(`${API}/api/v1/knowledge-bases/:kbId/documents/:docId/chunks`, ({ params }) => {
    const kbId = params.kbId as string;
    const docId = params.docId as string;
    if (!knowledgeBases.find((k) => k.id === kbId)) {
      return HttpResponse.json({ detail: "Knowledge base not found" }, { status: 404 });
    }
    const doc = (documentsByKb[kbId] ?? []).find((d) => d.id === docId);
    if (!doc) {
      return HttpResponse.json({ detail: "Document not found" }, { status: 404 });
    }
    return HttpResponse.json(chunksByDoc[docId] ?? []);
  }),

  http.get(`${API}/api/v1/conversations`, () => HttpResponse.json(conversations)),

  http.get(`${API}/api/v1/conversations/:id`, ({ params }) => {
    const id = params.id as string;
    const conv = conversations.find((c) => c.id === id);
    if (!conv) return HttpResponse.json({ detail: "Conversation not found" }, { status: 404 });
    return HttpResponse.json(conv);
  }),

  http.patch(`${API}/api/v1/conversations/:id`, async ({ params, request }) => {
    const id = params.id as string;
    const body = (await request.json()) as Partial<Conversation>;
    const conv = conversations.find((c) => c.id === id);
    if (!conv) return HttpResponse.json({ detail: "Conversation not found" }, { status: 404 });
    if (body.title !== undefined) conv.title = body.title;
    if (body.model !== undefined) conv.model = body.model;
    if (body.knowledge_base_id !== undefined) conv.knowledge_base_id = body.knowledge_base_id;
    conv.updated_at = new Date().toISOString();
    return HttpResponse.json(conv);
  }),

  http.post(`${API}/api/v1/conversations`, async ({ request }) => {
    const body = (await request.json()) as { title?: string };
    const now = new Date().toISOString();
    const conv: Conversation = {
      id: `conv-${Date.now()}`,
      title: body.title ?? "新对话",
      model: "deepseek/deepseek-v4-flash",
      created_at: now,
      updated_at: now,
    };
    conversations.unshift(conv);
    messagesByConv[conv.id] = [];
    return HttpResponse.json(conv, { status: 201 });
  }),

  http.get(`${API}/api/v1/conversations/:id/messages`, ({ params }) => {
    const id = params.id as string;
    return HttpResponse.json(messagesByConv[id] ?? []);
  }),

  http.post(`${API}/api/v1/conversations/:id/regenerate`, async ({ params }) => {
    const convId = params.id as string;
    if (!messagesByConv[convId]) messagesByConv[convId] = [];
    // Drop trailing assistant
    while (
      messagesByConv[convId].length &&
      messagesByConv[convId][messagesByConv[convId].length - 1].role === "assistant"
    ) {
      messagesByConv[convId].pop();
    }
    const answer = "**重新生成的回复**: 这是 mock 的二次答复。";
    const stream = new ReadableStream({
      async start(controller) {
        const enc = new TextEncoder();
        controller.enqueue(enc.encode(sse("reasoning", { delta: "让我换个角度回答..." })));
        await delay(50);
        for (const c of (answer.match(/.{1,6}/g) ?? [])) {
          controller.enqueue(enc.encode(sse("content", { delta: c })));
          await delay(15);
        }
        controller.enqueue(
          enc.encode(
            sse("done", {
              message_id: `msg-a-regen-${Date.now()}`,
              status: "completed",
              usage: { prompt_tokens: 12, completion_tokens: 8, total_tokens: 20 },
            }),
          ),
        );
        controller.close();
        messagesByConv[convId].push({
          id: `msg-a-regen-${Date.now()}`,
          conversation_id: convId,
          role: "assistant",
          content: answer,
          status: "completed",
          created_at: new Date().toISOString(),
        });
      },
    });
    return new HttpResponse(stream, {
      headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache" },
    });
  }),

  http.post(`${API}/api/v1/conversations/:id/messages`, async ({ params, request }) => {
    const convId = params.id as string;
    const body = (await request.json()) as { content: string; knowledge_base_id?: string | null };
    const conv = conversations.find((c) => c.id === convId);

    if (!messagesByConv[convId]) messagesByConv[convId] = [];
    const userMsg: Message = {
      id: `msg-u-${Date.now()}`,
      conversation_id: convId,
      role: "user",
      content: body.content,
      status: "completed",
      created_at: new Date().toISOString(),
    };
    messagesByConv[convId].push(userMsg);

    const kbId = body.knowledge_base_id ?? conv?.knowledge_base_id ?? null;
    const citations = kbId ? mockCitationsForKb(kbId) : [];

    const reasoning =
      citations.length > 0
        ? "用户选择了知识库。我需要从检索到的片段中组织答案，并在回复中标注引用来源。"
        : "用户问的是概念性问题。我需要先解释 RAG 的全称 Retrieval-Augmented Generation，" +
          "然后说明它如何结合检索与生成，最后举一个简单例子。";
    const answer =
      citations.length > 0
        ? "**根据知识库资料**，RAG 的工作方式是：\n\n" +
          "1. 从已上传文档中检索相关切片\n" +
          "2. 将片段作为上下文注入 Prompt\n" +
          "3. 在回答中通过引用角标 [1][2] 标注来源\n\n" +
          `> 本次 mock 检索到 ${citations.length} 条相关片段。`
        : "**RAG（Retrieval-Augmented Generation）** 是一种将「检索」与「生成」结合的技术：\n\n" +
          "1. 先从知识库检索相关文档片段\n" +
          "2. 把这些片段作为上下文注入 Prompt\n" +
          "3. 让大模型基于真实资料生成回答";

    const stream = new ReadableStream({
      async start(controller) {
        const enc = new TextEncoder();
        for (const citation of citations) {
          controller.enqueue(enc.encode(sse("citation", citation)));
          await delay(20);
        }
        for (let i = 0; i < reasoning.length; i += 4) {
          controller.enqueue(enc.encode(sse("reasoning", { delta: reasoning.slice(i, i + 4) })));
          await delay(8);
        }
        const chunks = answer.match(/.{1,6}/g) ?? [];
        for (const c of chunks) {
          controller.enqueue(enc.encode(sse("content", { delta: c })));
          await delay(25);
        }
        const assistantId = `msg-a-${Date.now()}`;
        controller.enqueue(
          enc.encode(
            sse("done", {
              message_id: assistantId,
              model: "deepseek/deepseek-v4-flash",
              status: "completed",
              usage: { prompt_tokens: 42, completion_tokens: 128, total_tokens: 170 },
              reasoning_duration_ms: 3200,
            }),
          ),
        );
        controller.close();

        messagesByConv[convId].push({
          id: assistantId,
          conversation_id: convId,
          role: "assistant",
          content: answer,
          reasoning_content: reasoning,
          reasoning_duration_ms: 3200,
          model: "deepseek/deepseek-v4-flash",
          status: "completed",
          citations: citations.length ? citations : undefined,
          created_at: new Date().toISOString(),
        });
      },
    });

    return new HttpResponse(stream, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
      },
    });
  }),

  http.get(`${API}/api/v1/admin/users`, ({ request }) => {
    const url = new URL(request.url);
    const q = (url.searchParams.get("q") ?? "").toLowerCase();
    const role = url.searchParams.get("role");
    const active = url.searchParams.get("is_active");
    let rows = [...mockAdminUsers];
    if (q) rows = rows.filter((u) => u.email.toLowerCase().includes(q));
    if (role) rows = rows.filter((u) => u.role === role);
    if (active === "true") rows = rows.filter((u) => u.is_active);
    if (active === "false") rows = rows.filter((u) => !u.is_active);
    return HttpResponse.json(rows);
  }),

  http.patch(`${API}/api/v1/admin/users/:userId`, async ({ params, request }) => {
    const userId = params.userId as string;
    const body = (await request.json()) as { role?: User["role"]; is_active?: boolean };
    const idx = mockAdminUsers.findIndex((u) => u.id === userId);
    if (idx === -1) return HttpResponse.json({ detail: "User not found" }, { status: 404 });
    if (userId === MOCK_ADMIN.id && body.is_active === false) {
      return HttpResponse.json({ detail: "Cannot deactivate your own account" }, { status: 403 });
    }
    const row = mockAdminUsers[idx];
    if (body.role !== undefined) row.role = body.role;
    if (body.is_active !== undefined) row.is_active = body.is_active;
    return HttpResponse.json(row);
  }),

  http.get(`${API}/api/v1/admin/models`, () => {
    const models = mockAdminModels.map((m) => ({
      ...m,
      enabled: !mockDisabledModelIds.has(m.id),
      available: m.available && !mockDisabledModelIds.has(m.id),
    }));
    return HttpResponse.json(models);
  }),

  http.patch(`${API}/api/v1/admin/models/:modelId`, async ({ params, request }) => {
    const modelId = decodeURIComponent(params.modelId as string);
    const body = (await request.json()) as { enabled: boolean };
    const model = mockAdminModels.find((m) => m.id === modelId);
    if (!model) return HttpResponse.json({ detail: "Model not found" }, { status: 404 });
    if (body.enabled) mockDisabledModelIds.delete(modelId);
    else mockDisabledModelIds.add(modelId);
    return HttpResponse.json({
      ...model,
      enabled: body.enabled,
      available: model.available && body.enabled,
    });
  }),

  http.get(`${API}/api/v1/admin/providers`, () => HttpResponse.json(mockProviders)),

  http.get(`${API}/api/v1/admin/api-keys`, () => HttpResponse.json(mockApiKeys)),

  http.post(`${API}/api/v1/admin/api-keys`, async ({ request }) => {
    const body = (await request.json()) as { name: string };
    const secret = `cgpt_mock_${Math.random().toString(36).slice(2, 14)}`;
    const row: MockApiKeyRow = {
      id: `key-${Date.now()}`,
      user_id: MOCK_ADMIN.id,
      name: body.name,
      key_prefix: secret.slice(0, 12),
      is_active: true,
      created_at: new Date().toISOString(),
      last_used_at: null,
    };
    mockApiKeys.unshift(row);
    return HttpResponse.json({ key: row, secret }, { status: 201 });
  }),

  http.delete(`${API}/api/v1/admin/api-keys/:keyId`, ({ params }) => {
    const keyId = params.keyId as string;
    const row = mockApiKeys.find((k) => k.id === keyId);
    if (!row) return HttpResponse.json({ detail: "API key not found" }, { status: 404 });
    row.is_active = false;
    return new HttpResponse(null, { status: 204 });
  }),

  http.get(`${API}/api/v1/admin/usage/summary`, () =>
    HttpResponse.json({
      days: 7,
      total_requests: 42,
      total_tokens: 128_400,
      total_cost_usd: 0.1856,
      active_users: 3,
      tokens_today: 12_300,
    }),
  ),

  http.get(`${API}/api/v1/admin/usage/by-model`, () =>
    HttpResponse.json([
      { model: "deepseek/deepseek-v4-flash", requests: 28, tokens: 98000, cost_usd: 0.12 },
      { model: "openai/gpt-4o-mini", requests: 14, tokens: 30400, cost_usd: 0.0656 },
    ]),
  ),

  http.get(`${API}/api/v1/admin/usage/daily`, () =>
    HttpResponse.json([
      { date: "2026-05-20", requests: 10, tokens: 32000, cost_usd: 0.04 },
      { date: "2026-05-21", requests: 15, tokens: 48000, cost_usd: 0.07 },
      { date: "2026-05-22", requests: 17, tokens: 48400, cost_usd: 0.0756 },
    ]),
  ),

  http.get(`${API}/api/v1/admin/usage/recent`, () =>
    HttpResponse.json([
      {
        id: "usage-1",
        user_email: "admin@test.local",
        model: "deepseek/deepseek-v4-flash",
        total_tokens: 820,
        cost_usd: 0.0012,
        latency_ms: 1400,
        created_at: new Date().toISOString(),
      },
    ]),
  ),
];
