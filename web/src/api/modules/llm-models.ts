import client from "../client";

export interface LlmChatModelRow {
  model_id: string;
  sort_order: number;
}

/** 数据库中已同步的硅基流动「对话」模型（需登录） */
export async function listLlmChatModels(): Promise<LlmChatModelRow[]> {
  const { data } = await client.get<LlmChatModelRow[]>("/llm/chat-models");
  return data;
}

export async function syncLlmChatModels(): Promise<{ ok: boolean; synced: number; message?: string }> {
  const { data } = await client.post<{ ok: boolean; synced: number; message?: string }>("/llm/chat-models/sync");
  return data;
}
