import client from "../client";
import { apiAbsoluteUrl } from "../../config/apiBase";

export interface AssistantRetrievedLiterature {
  literature_id: number;
  title: string;
  score: number;
  abstract_preview: string;
}

export interface AssistantRetrievedChunk {
  literature_id: number;
  score: number;
  text: string;
}

export interface AssistantRetrievalTrace {
  query: string;
  abstract_candidates: AssistantRetrievedLiterature[];
  selected_literature_ids: number[];
  chunk_candidates: AssistantRetrievedChunk[];
  used_context_chunks: AssistantRetrievedChunk[];
}

export interface RetrievalSettings {
  abstract_threshold: number;
  chunk_threshold: number;
  abstract_top_k: number;
  chunk_top_k: number;
  rerank_top_n: number;
  max_context_chunks: number;
  max_selected_literature: number;
  llm_model: string;
}

export const DEFAULT_RETRIEVAL_SETTINGS: RetrievalSettings = {
  abstract_threshold: 0.8,
  chunk_threshold: 0.8,
  abstract_top_k: 40,
  chunk_top_k: 50,
  rerank_top_n: 20,
  max_context_chunks: 8,
  max_selected_literature: 6,
  llm_model: "",
};

// ── Conversation API ──

export interface ConversationOut {
  id: number;
  user_id: number;
  project_id: number;
  project_name: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessageOut {
  id: number;
  role: string;
  query: string;
  answer: string;
  model: string;
  retrieval_json: string;
  created_at: string;
}

export interface ConversationDetail extends ConversationOut {
  messages: ConversationMessageOut[];
}

export async function listConversations(projectId?: number): Promise<ConversationOut[]> {
  const params: Record<string, string> = {};
  if (projectId != null) params.project_id = String(projectId);
  const { data } = await client.get<ConversationOut[]>("/conversations", { params });
  return data;
}

export async function getConversation(id: number): Promise<ConversationDetail> {
  const { data } = await client.get<ConversationDetail>(`/conversations/${id}`);
  return data;
}

export async function createConversation(projectId: number, title: string): Promise<ConversationOut> {
  const { data } = await client.post<ConversationOut>("/conversations", {
    project_id: projectId,
    title,
  });
  return data;
}

export async function deleteConversation(id: number): Promise<void> {
  await client.delete(`/conversations/${id}`);
}

// ── Stream API ──

type StreamStepEvent = {
  type: "step";
  step: string;
  message: string;
};

type StreamMetaEvent = {
  type: "meta";
  conversation_id: number;
  conversation_title: string;
  project_name: string;
  retrieval: AssistantRetrievalTrace;
};

type StreamTokenEvent = {
  type: "token";
  content: string;
};

type StreamDoneEvent = {
  type: "done";
  model: string;
  answer: string;
  conversation_id: number;
  conversation_title: string;
};

type StreamErrorEvent = {
  type: "error";
  message: string;
};

type StreamEvent = StreamStepEvent | StreamMetaEvent | StreamTokenEvent | StreamDoneEvent | StreamErrorEvent;

export async function streamAssistant(
  projectId: number,
  query: string,
  conversationId: number | undefined,
  settings: RetrievalSettings,
  handlers: {
    onStep?: (event: StreamStepEvent) => void;
    onMeta?: (event: StreamMetaEvent) => void;
    onToken?: (token: string) => void;
    onDone?: (event: StreamDoneEvent) => void;
    onError?: (message: string) => void;
  }
) {
  const token = localStorage.getItem("access_token");
  const t0 = performance.now();
  const log = (msg: string) => console.log(`[SSE +${((performance.now() - t0) / 1000).toFixed(1)}s] ${msg}`);

  log("fetch start");
  const response = await fetch(
    apiAbsoluteUrl("/api/v1/assistant/chat/stream"),
    {
      method: "POST",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        project_id: projectId,
        query,
        conversation_id: conversationId ?? null,
        ...settings,
      }),
    }
  );
  log(`fetch response: ${response.status} content-type=${response.headers.get("content-type")}`);
  if (!response.ok || !response.body) {
    throw new Error(`流式请求失败（${response.status}）`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let readCount = 0;
  let tokenCount = 0;

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      log(`reader done after ${readCount} reads, ${tokenCount} tokens`);
      break;
    }
    readCount++;
    const chunk = decoder.decode(value, { stream: true });
    if (readCount <= 5) {
      log(`read#${readCount} (${value.byteLength}B): ${chunk.slice(0, 100)}...`);
    }
    buffer += chunk;
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) {
      const trimmed = part.trim();
      if (!trimmed) continue;
      const dataPrefix = "data: ";
      const idx = trimmed.indexOf(dataPrefix);
      if (idx === -1) continue;
      const payloadText = trimmed.slice(idx + dataPrefix.length).trim();
      if (!payloadText) continue;
      let payload: StreamEvent;
      try {
        payload = JSON.parse(payloadText) as StreamEvent;
      } catch {
        continue;
      }
      if (payload.type === "step") {
        log(`event: step ${payload.step}`);
        handlers.onStep?.(payload);
      } else if (payload.type === "meta") {
        log("event: meta");
        handlers.onMeta?.(payload);
      } else if (payload.type === "token") {
        tokenCount++;
        if (tokenCount <= 3 || tokenCount % 50 === 0) {
          log(`event: token#${tokenCount}`);
        }
        handlers.onToken?.(payload.content);
      } else if (payload.type === "done") {
        log(`event: done (total tokens=${tokenCount})`);
        handlers.onDone?.(payload);
      } else if (payload.type === "error") {
        log(`event: error ${payload.message}`);
        handlers.onError?.(payload.message);
      }
    }
  }

  // Flush remaining buffer
  if (buffer.trim()) {
    const trimmed = buffer.trim();
    const dataPrefix = "data: ";
    const idx = trimmed.indexOf(dataPrefix);
    if (idx !== -1) {
      const payloadText = trimmed.slice(idx + dataPrefix.length).trim();
      if (payloadText) {
        try {
          const payload = JSON.parse(payloadText) as StreamEvent;
          log(`flush: ${payload.type}`);
          if (payload.type === "step") handlers.onStep?.(payload);
          else if (payload.type === "meta") handlers.onMeta?.(payload);
          else if (payload.type === "token") handlers.onToken?.(payload.content);
          else if (payload.type === "done") handlers.onDone?.(payload);
          else if (payload.type === "error") handlers.onError?.(payload.message);
        } catch { /* incomplete frame, ignore */ }
      }
    }
  }
}
