import client from "../client";
import { apiAbsoluteUrl } from "../../config/apiBase";

// ── Types ────────────────────────────────────────────────────

export interface AgentConversation {
  id: number;
  user_id: number;
  paper_project_id: number | null;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface AgentMessage {
  id: number;
  role: string;
  content: string;
  tool_calls_json: string;
  created_at: string;
}

export interface AgentConversationDetail extends AgentConversation {
  messages: AgentMessage[];
}

export interface PaperAgentPreferences {
  default_literature_project_id: number | null;
  default_literature_project_name: string | null;
}

export async function getPaperAgentPreferences(): Promise<PaperAgentPreferences> {
  const { data } = await client.get<PaperAgentPreferences>("/paper/agent/preferences");
  return data;
}

export async function patchPaperAgentPreferences(
  payload: { default_literature_project_id: number | null }
): Promise<PaperAgentPreferences> {
  const { data } = await client.patch<PaperAgentPreferences>(
    "/paper/agent/preferences",
    payload
  );
  return data;
}

export interface AgentMemory {
  id: number;
  user_id: number;
  paper_project_id: number | null;
  category: string;
  content: string;
  source: string;
  importance: number;
  access_count: number;
  created_at: string;
  updated_at: string;
}

// ── Conversation API ─────────────────────────────────────────

export async function listAgentConversations(
  projectId: number
): Promise<AgentConversation[]> {
  const { data } = await client.get(
    `/paper/projects/${projectId}/agent/conversations`
  );
  return data;
}

export async function getAgentConversation(
  projectId: number,
  convId: number
): Promise<AgentConversationDetail> {
  const { data } = await client.get(
    `/paper/projects/${projectId}/agent/conversations/${convId}`
  );
  return data;
}

export async function deleteAgentConversation(
  projectId: number,
  convId: number
): Promise<void> {
  await client.delete(
    `/paper/projects/${projectId}/agent/conversations/${convId}`
  );
}

// ── Memory API ───────────────────────────────────────────────

export async function listAgentMemories(
  projectId: number,
  category?: string
): Promise<AgentMemory[]> {
  const params: Record<string, string> = {};
  if (category) params.category = category;
  const { data } = await client.get(
    `/paper/projects/${projectId}/agent/memories`,
    { params }
  );
  return data;
}

export async function updateAgentMemory(
  projectId: number,
  memoryId: number,
  payload: { content?: string; importance?: number }
): Promise<AgentMemory> {
  const { data } = await client.patch(
    `/paper/projects/${projectId}/agent/memories/${memoryId}`,
    payload
  );
  return data;
}

export async function deleteAgentMemory(
  projectId: number,
  memoryId: number
): Promise<void> {
  await client.delete(
    `/paper/projects/${projectId}/agent/memories/${memoryId}`
  );
}

// ── SSE Stream ───────────────────────────────────────────────

type StreamMetaEvent = {
  type: "meta";
  conversation_id: number;
  conversation_title: string;
};

type StreamStepEvent = {
  type: "step";
  step: number;
  message: string;
};

type StreamThoughtEvent = {
  type: "thought";
  thought: string;
  step: number;
};

type StreamToolCallEvent = {
  type: "tool_call";
  tool: string;
  args: string;
  step: number;
};

type StreamToolResultEvent = {
  type: "tool_result";
  tool: string;
  result: string;
  step: number;
};

type StreamFileChangedEvent = {
  type: "file_changed";
  filename: string;
  action: "create" | "update";
};

type StreamMemorySavedEvent = {
  type: "memory_saved";
  category: string;
  content: string;
};

type StreamTokenEvent = {
  type: "token";
  content: string;
};

type StreamDoneEvent = {
  type: "done";
  answer: string;
  conversation_id: number;
  conversation_title: string;
};

type StreamMemoryUpdatedEvent = {
  type: "memory_updated";
  extracted_count: number;
};

type StreamCompileDoneEvent = {
  type: "compile_done";
  success: boolean;
  step?: number;
};

type StreamErrorEvent = {
  type: "error";
  message: string;
};

export type AgentStreamEvent =
  | StreamMetaEvent
  | StreamStepEvent
  | StreamThoughtEvent
  | StreamToolCallEvent
  | StreamToolResultEvent
  | StreamFileChangedEvent
  | StreamMemorySavedEvent
  | StreamTokenEvent
  | StreamDoneEvent
  | StreamMemoryUpdatedEvent
  | StreamCompileDoneEvent
  | StreamErrorEvent;

export interface AgentStreamHandlers {
  onMeta?: (e: StreamMetaEvent) => void;
  onStep?: (e: StreamStepEvent) => void;
  onThought?: (e: StreamThoughtEvent) => void;
  onToolCall?: (e: StreamToolCallEvent) => void;
  onToolResult?: (e: StreamToolResultEvent) => void;
  onFileChanged?: (e: StreamFileChangedEvent) => void;
  onMemorySaved?: (e: StreamMemorySavedEvent) => void;
  onToken?: (token: string) => void;
  onDone?: (e: StreamDoneEvent) => void;
  onMemoryUpdated?: (e: StreamMemoryUpdatedEvent) => void;
  onCompileDone?: (e: StreamCompileDoneEvent) => void;
  onError?: (message: string) => void;
}

function dispatchAgentEvent(event: AgentStreamEvent, handlers: AgentStreamHandlers) {
  switch (event.type) {
    case "meta":
      handlers.onMeta?.(event);
      break;
    case "step":
      handlers.onStep?.(event);
      break;
    case "thought":
      handlers.onThought?.(event);
      break;
    case "tool_call":
      handlers.onToolCall?.(event);
      break;
    case "tool_result":
      handlers.onToolResult?.(event);
      break;
    case "file_changed":
      handlers.onFileChanged?.(event);
      break;
    case "memory_saved":
      handlers.onMemorySaved?.(event);
      break;
    case "token":
      handlers.onToken?.(event.content);
      break;
    case "done":
      handlers.onDone?.(event);
      break;
    case "memory_updated":
      handlers.onMemoryUpdated?.(event);
      break;
    case "compile_done":
      handlers.onCompileDone?.(event);
      break;
    case "error":
      handlers.onError?.(event.message);
      break;
  }
}

/** 解析一条 SSE 片段（可含多行，以 data: 开头） */
function parseSsePart(part: string): AgentStreamEvent | null {
  const trimmed = part.trim();
  if (!trimmed) return null;
  const idx = trimmed.indexOf("data: ");
  if (idx === -1) return null;
  const payloadText = trimmed.slice(idx + 6).trim();
  if (!payloadText) return null;
  try {
    return JSON.parse(payloadText) as AgentStreamEvent;
  } catch {
    return null;
  }
}

export async function streamAgentChat(
  projectId: number,
  query: string,
  conversationId: number | undefined,
  handlers: AgentStreamHandlers,
  options?: { llmModel?: string; literatureProjectId?: number }
) {
  const token = localStorage.getItem("access_token");
  const url = apiAbsoluteUrl(
    `/api/v1/paper/projects/${projectId}/agent/chat/stream`
  );
  const body: Record<string, unknown> = {
    query,
    conversation_id: conversationId ?? null,
    llm_model: options?.llmModel || null,
  };
  if (options?.literatureProjectId != null) {
    body.literature_project_id = options.literatureProjectId;
  }
  const response = await fetch(url, {
    method: "POST",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  });

  if (!response.ok || !response.body) {
    throw new Error(`Agent 请求失败（${response.status}）`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      buffer += decoder.decode();
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const part of parts) {
      const ev = parseSsePart(part);
      if (ev) dispatchAgentEvent(ev, handlers);
    }
  }

  // 流结束：处理残留 buffer（避免最后一条 data 未以 \n\n 结尾时丢失 done）
  buffer = buffer.trim();
  if (buffer) {
    if (buffer.includes("\n\n")) {
      for (const part of buffer.split("\n\n")) {
        const ev = parseSsePart(part);
        if (ev) dispatchAgentEvent(ev, handlers);
      }
    } else {
      const ev = parseSsePart(buffer);
      if (ev) dispatchAgentEvent(ev, handlers);
    }
  }
}
