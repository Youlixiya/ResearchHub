import client from "../client";

// ── Token ──

export async function saveToken(token: string) {
  const { data } = await client.post("/code-dev/token", { token });
  return data;
}

export async function getTokenStatus() {
  const { data } = await client.get("/code-dev/token");
  return data as { configured: boolean; masked_token: string | null };
}

export async function deleteToken() {
  const { data } = await client.delete("/code-dev/token");
  return data;
}

// ── Instances ──

export interface InstanceItem {
  uuid: string;
  name: string;
  status: string;
  sub_status: string;
  region_name: string;
  region_sign: string;
  gpu_spec_uuid: string;
  req_gpu_amount: number;
  charge_type: string;
  start_mode: string;
  created_at: string;
  started_at: string | null;
  stopped_at: string | null;
}

export interface InstanceListResponse {
  items: InstanceItem[];
  page_index: number;
  page_size: number;
  result_total: number;
  max_page: number;
}

export async function listInstances(pageIndex = 1, pageSize = 20) {
  const { data } = await client.get("/code-dev/instances", {
    params: { page_index: pageIndex, page_size: pageSize },
  });
  return data as InstanceListResponse;
}

export interface CreateInstanceParams {
  gpu_spec_uuid: string;
  image_uuid: string;
  req_gpu_amount?: number;
  cuda_v_from?: number;
  expand_system_disk_by_gb?: number;
  data_center_list?: string[];
  instance_name?: string;
}

export async function createInstance(params: CreateInstanceParams) {
  const { data } = await client.post("/code-dev/instances", params);
  return data as { instance_uuid: string };
}

export async function getInstanceStatus(uuid: string) {
  const { data } = await client.get(`/code-dev/instances/${uuid}/status`);
  return data as { instance_uuid: string; status: string };
}

export async function getInstanceSnapshot(uuid: string) {
  const { data } = await client.get(`/code-dev/instances/${uuid}/snapshot`);
  return data;
}

export async function powerOn(uuid: string) {
  const { data } = await client.post(`/code-dev/instances/${uuid}/power-on`);
  return data;
}

export async function powerOff(uuid: string) {
  const { data } = await client.post(`/code-dev/instances/${uuid}/power-off`);
  return data;
}

export async function releaseInstance(uuid: string) {
  const { data } = await client.post(`/code-dev/instances/${uuid}/release`);
  return data;
}

// ── Claude Code ──

export interface ClaudeSetupParams {
  provider_type: "anthropic" | "openai";
  api_key: string;
  base_url?: string;
  model?: string;
  http_proxy?: string;
  claude_settings_env?: Record<string, string>;
  ssh_host?: string;
  ssh_port?: number;
  ssh_password?: string;
}

export async function setupClaude(uuid: string, params: ClaudeSetupParams) {
  const { data } = await client.post(
    `/code-dev/instances/${uuid}/setup-claude`,
    params,
    { timeout: 360000 }
  );
  return data as { success: boolean; message: string; output: string };
}
