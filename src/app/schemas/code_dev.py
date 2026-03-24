from __future__ import annotations

from pydantic import BaseModel, Field


# ── Token ──

class TokenSaveRequest(BaseModel):
    token: str = Field(min_length=10, description="AutoDL developer token")


class TokenStatusResponse(BaseModel):
    configured: bool
    masked_token: str | None = None


# ── Instance create ──

class InstanceCreateRequest(BaseModel):
    gpu_spec_uuid: str = Field(description="GPU spec ID, e.g. 'pro6000-p', 'h800'")
    image_uuid: str = Field(description="Private image UUID")
    req_gpu_amount: int = Field(default=1, ge=1, le=4)
    cuda_v_from: int = Field(default=118, description="Min CUDA version, e.g. 118 means >=11.8")
    expand_system_disk_by_gb: int = Field(default=0, ge=0, le=500)
    data_center_list: list[str] | None = Field(
        default=None, description="e.g. ['westDC3','beijingDC2']"
    )
    instance_name: str = Field(default="")


class InstanceCreateResponse(BaseModel):
    instance_uuid: str


# ── Instance list ──

class InstanceItem(BaseModel):
    uuid: str
    name: str = ""
    status: str
    sub_status: str = ""
    region_name: str = ""
    region_sign: str = ""
    gpu_spec_uuid: str = ""
    req_gpu_amount: int = 1
    charge_type: str = ""
    start_mode: str = ""
    created_at: str = ""
    started_at: str | None = None
    stopped_at: str | None = None


class InstanceListResponse(BaseModel):
    items: list[InstanceItem] = []
    page_index: int = 1
    page_size: int = 20
    result_total: int = 0
    max_page: int = 0


# ── Instance status ──

class InstanceStatusResponse(BaseModel):
    instance_uuid: str
    status: str


# ── Instance snapshot ──

class InstanceSnapshotResponse(BaseModel):
    ssh_command: str = ""
    proxy_host: str = ""
    ssh_port: int = 0
    root_password: str = ""
    jupyter_domain: str = ""
    jupyter_token: str = ""
    region_sign: str = ""
    snapshot_gpu_alias_name: str = ""
    payg_price: int = 0
    service_6006_domain: str = ""
    service_6008_domain: str = ""


# ── Claude Code setup ──

class ClaudeSetupRequest(BaseModel):
    provider_type: str = Field(default="anthropic", description="'anthropic' or 'openai'")
    api_key: str = Field(default="")
    base_url: str = Field(default="")
    model: str = Field(default="")
    http_proxy: str = Field(default="")
    claude_settings_env: dict[str, str] = Field(
        default_factory=dict, description="Extra env vars for ~/.claude/settings.json"
    )
    ssh_host: str = Field(default="")
    ssh_port: int = Field(default=0)
    ssh_password: str = Field(default="")


class ClaudeSetupResponse(BaseModel):
    success: bool
    message: str
    output: str = ""
