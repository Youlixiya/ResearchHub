"""Code-dev router: AutoDL instance management, SSH terminal bridge, Claude Code setup."""

from __future__ import annotations

import asyncio
import logging

import asyncssh
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_current_user_id, get_db_session
from app.core.encryption import decrypt_token, encrypt_token
from app.models.autodl_token import AutoDLToken
from app.schemas.code_dev import (
    ClaudeSetupRequest,
    ClaudeSetupResponse,
    InstanceCreateRequest,
    InstanceCreateResponse,
    InstanceItem,
    InstanceListResponse,
    InstanceSnapshotResponse,
    InstanceStatusResponse,
    TokenSaveRequest,
    TokenStatusResponse,
)
from app.services.autodl_service import AutoDLError, AutoDLService
from app.services.ssh_bridge import SSHBridge

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/code-dev", tags=["code-dev"])


# ── helpers ──


async def _get_autodl_token(user_id: int, db: AsyncSession) -> str:
    """Retrieve and decrypt the user's AutoDL token or raise 400."""
    row = await db.execute(select(AutoDLToken).where(AutoDLToken.user_id == user_id))
    record = row.scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=400, detail="AutoDL token not configured")
    return decrypt_token(record.encrypted_token)


def _autodl_svc(token: str) -> AutoDLService:
    return AutoDLService(token=token)


def _ws_authenticate(token_str: str | None) -> int:
    """Validate a JWT passed as WebSocket query param and return user_id."""
    if not token_str:
        raise ValueError("Missing token")
    payload = jwt.decode(token_str, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    sub = payload.get("sub")
    if sub is None:
        raise ValueError("Invalid token")
    return int(sub)


# ═══════════════════════════════════════════════════════════════════════
#  Token CRUD
# ═══════════════════════════════════════════════════════════════════════


@router.post("/token", response_model=TokenStatusResponse)
async def save_token(
    body: TokenSaveRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> TokenStatusResponse:
    encrypted = encrypt_token(body.token)
    row = await db.execute(select(AutoDLToken).where(AutoDLToken.user_id == user_id))
    record = row.scalar_one_or_none()
    if record is None:
        record = AutoDLToken(user_id=user_id, encrypted_token=encrypted)
        db.add(record)
    else:
        record.encrypted_token = encrypted
    await db.commit()
    masked = body.token[:6] + "***" + body.token[-4:]
    return TokenStatusResponse(configured=True, masked_token=masked)


@router.get("/token", response_model=TokenStatusResponse)
async def get_token_status(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> TokenStatusResponse:
    row = await db.execute(select(AutoDLToken).where(AutoDLToken.user_id == user_id))
    record = row.scalar_one_or_none()
    if record is None:
        return TokenStatusResponse(configured=False)
    plain = decrypt_token(record.encrypted_token)
    masked = plain[:6] + "***" + plain[-4:]
    return TokenStatusResponse(configured=True, masked_token=masked)


@router.delete("/token")
async def delete_token(
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    row = await db.execute(select(AutoDLToken).where(AutoDLToken.user_id == user_id))
    record = row.scalar_one_or_none()
    if record:
        await db.delete(record)
        await db.commit()
    return {"message": "Token deleted"}


# ═══════════════════════════════════════════════════════════════════════
#  Instance management
# ═══════════════════════════════════════════════════════════════════════


@router.get("/instances", response_model=InstanceListResponse)
async def list_instances(
    page_index: int = 1,
    page_size: int = 20,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> InstanceListResponse:
    token = await _get_autodl_token(user_id, db)
    try:
        data = await _autodl_svc(token).list_instances(page_index, page_size)
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc

    items: list[InstanceItem] = []
    for inst in data.get("list", []):
        started = inst.get("started_at", {})
        stopped = inst.get("stopped_at", {})
        items.append(
            InstanceItem(
                uuid=inst.get("uuid", ""),
                name=inst.get("name", ""),
                status=inst.get("status", ""),
                sub_status=inst.get("sub_status", ""),
                region_name=inst.get("region_name", ""),
                region_sign=inst.get("region_sign", ""),
                gpu_spec_uuid=inst.get("gpu_spec_uuid", ""),
                req_gpu_amount=inst.get("req_gpu_amount", 1),
                charge_type=inst.get("charge_type", ""),
                start_mode=inst.get("start_mode", ""),
                created_at=inst.get("created_at", ""),
                started_at=started.get("Time") if started.get("Valid") else None,
                stopped_at=stopped.get("Time") if stopped.get("Valid") else None,
            )
        )

    return InstanceListResponse(
        items=items,
        page_index=data.get("page_index", 1),
        page_size=data.get("page_size", 20),
        result_total=data.get("result_total", 0),
        max_page=data.get("max_page", 0),
    )


@router.post("/instances", response_model=InstanceCreateResponse)
async def create_instance(
    body: InstanceCreateRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> InstanceCreateResponse:
    token = await _get_autodl_token(user_id, db)
    try:
        instance_uuid = await _autodl_svc(token).create_instance(
            gpu_spec_uuid=body.gpu_spec_uuid,
            image_uuid=body.image_uuid,
            req_gpu_amount=body.req_gpu_amount,
            cuda_v_from=body.cuda_v_from,
            expand_system_disk_by_gb=body.expand_system_disk_by_gb,
            data_center_list=body.data_center_list,
            instance_name=body.instance_name,
        )
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc
    return InstanceCreateResponse(instance_uuid=instance_uuid)


@router.get("/instances/{uuid}/status", response_model=InstanceStatusResponse)
async def get_instance_status(
    uuid: str,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> InstanceStatusResponse:
    token = await _get_autodl_token(user_id, db)
    try:
        st = await _autodl_svc(token).get_status(uuid)
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc
    return InstanceStatusResponse(instance_uuid=uuid, status=st)


@router.get("/instances/{uuid}/snapshot", response_model=InstanceSnapshotResponse)
async def get_instance_snapshot(
    uuid: str,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> InstanceSnapshotResponse:
    token = await _get_autodl_token(user_id, db)
    try:
        snap = await _autodl_svc(token).get_snapshot(uuid)
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc
    return InstanceSnapshotResponse(
        ssh_command=snap.get("ssh_command", ""),
        proxy_host=snap.get("proxy_host", ""),
        ssh_port=snap.get("ssh_port", 0),
        root_password=snap.get("root_password", ""),
        jupyter_domain=snap.get("jupyter_domain", ""),
        jupyter_token=snap.get("jupyter_token", ""),
        region_sign=snap.get("region_sign", ""),
        snapshot_gpu_alias_name=snap.get("snapshot_gpu_alias_name", ""),
        payg_price=snap.get("payg_price", 0),
        service_6006_domain=snap.get("service_6006_domain", ""),
        service_6008_domain=snap.get("service_6008_domain", ""),
    )


@router.post("/instances/{uuid}/power-on")
async def power_on_instance(
    uuid: str,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    token = await _get_autodl_token(user_id, db)
    try:
        await _autodl_svc(token).power_on(uuid)
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc
    return {"message": "Power on request sent", "instance_uuid": uuid}


@router.post("/instances/{uuid}/power-off")
async def power_off_instance(
    uuid: str,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    token = await _get_autodl_token(user_id, db)
    try:
        await _autodl_svc(token).power_off(uuid)
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc
    return {"message": "Power off request sent", "instance_uuid": uuid}


@router.post("/instances/{uuid}/release")
async def release_instance(
    uuid: str,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    token = await _get_autodl_token(user_id, db)
    try:
        await _autodl_svc(token).release(uuid)
    except AutoDLError as exc:
        raise HTTPException(status_code=502, detail=exc.msg) from exc
    return {"message": "Release request sent", "instance_uuid": uuid}


# ═══════════════════════════════════════════════════════════════════════
#  WebSocket SSH terminal (manual SSH mode — no AutoDL API needed)
# ═══════════════════════════════════════════════════════════════════════


@router.websocket("/terminal/manual")
async def terminal_manual_ws(
    websocket: WebSocket,
    token: str | None = None,
    host: str = "",
    port: int = 22,
    password: str = "",
) -> None:
    try:
        _ws_authenticate(token)
    except (JWTError, ValueError):
        await websocket.close(code=4001, reason="Authentication failed")
        return

    if not host or not password:
        await websocket.close(code=4004, reason="Missing host or password")
        return

    await websocket.accept()
    await websocket.send_text(f"Connecting to {host}:{port}...\r\n")

    bridge = SSHBridge(
        websocket=websocket,
        host=host,
        port=port,
        username="root",
        password=password,
    )
    try:
        await bridge.run()
    except WebSocketDisconnect:
        pass
    finally:
        await bridge.close()


# ═══════════════════════════════════════════════════════════════════════
#  WebSocket SSH terminal (Pro API mode — auto-fetch SSH credentials)
# ═══════════════════════════════════════════════════════════════════════


@router.websocket("/terminal/{uuid}")
async def terminal_ws(websocket: WebSocket, uuid: str, token: str | None = None) -> None:
    # Authenticate via query param
    try:
        user_id = _ws_authenticate(token)
    except (JWTError, ValueError):
        await websocket.close(code=4001, reason="Authentication failed")
        return

    await websocket.accept()

    # Get AutoDL token from DB
    from app.core.database import SessionLocal  # local import to avoid circular

    async with SessionLocal() as db:
        row = await db.execute(select(AutoDLToken).where(AutoDLToken.user_id == user_id))
        record = row.scalar_one_or_none()
        if record is None:
            await websocket.send_text("\x1b[31mAutoDL token not configured.\x1b[0m\r\n")
            await websocket.close(code=4002, reason="Token not configured")
            return
        autodl_token = decrypt_token(record.encrypted_token)

    # Fetch SSH credentials via AutoDL API
    svc = _autodl_svc(autodl_token)
    try:
        snap = await svc.get_snapshot(uuid)
    except AutoDLError as exc:
        await websocket.send_text(f"\x1b[31mAutoDL API error: {exc.msg}\x1b[0m\r\n")
        await websocket.close(code=4003, reason="AutoDL API error")
        return

    host = snap.get("proxy_host", "")
    port = snap.get("ssh_port", 22)
    password = snap.get("root_password", "")

    if not host or not password:
        await websocket.send_text(
            "\x1b[31mSSH info unavailable. Is the instance running?\x1b[0m\r\n"
        )
        await websocket.close(code=4004, reason="SSH info unavailable")
        return

    await websocket.send_text(f"Connecting to {host}:{port}...\r\n")

    bridge = SSHBridge(
        websocket=websocket,
        host=host,
        port=port,
        username="root",
        password=password,
    )
    try:
        await bridge.run()
    except WebSocketDisconnect:
        pass
    finally:
        await bridge.close()


# ═══════════════════════════════════════════════════════════════════════
#  Claude Code one-click setup
# ═══════════════════════════════════════════════════════════════════════

_CLAUDE_INSTALL_SCRIPT = r"""
set -e

{proxy_setup}

export NPM_CONFIG_REGISTRY=https://registry.npmmirror.com

echo ">>> 检查 Node.js ..."
if ! command -v node &>/dev/null; then
    echo ">>> 安装 Node.js ..."
    if command -v apt-get &>/dev/null; then
        curl -fsSL https://deb.nodesource.com/setup_lts.x | bash - 2>&1 || true
        apt-get install -y nodejs 2>&1 || {
            if command -v conda &>/dev/null; then
                conda install -y -c conda-forge nodejs 2>&1
            else
                NODE_V="v20.18.1"
                ARCH=$(uname -m); case "$ARCH" in x86_64) ARCH="x64" ;; aarch64) ARCH="arm64" ;; esac
                curl -fsSL "https://npmmirror.com/mirrors/node/${NODE_V}/node-${NODE_V}-linux-${ARCH}.tar.xz" -o /tmp/node.tar.xz
                tar -xf /tmp/node.tar.xz -C /usr/local --strip-components=1 && rm -f /tmp/node.tar.xz
            fi
        }
    elif command -v conda &>/dev/null; then
        conda install -y -c conda-forge nodejs 2>&1
    fi
fi
if ! command -v node &>/dev/null; then echo "ERROR: Node.js 安装失败"; exit 1; fi
echo "    Node.js $(node --version) / npm $(npm --version)"

npm config set registry https://registry.npmmirror.com 2>/dev/null

if command -v claude &>/dev/null; then
    echo ">>> Claude Code 已安装: $(claude --version 2>/dev/null || echo 'installed')"
else
    echo ">>> 安装 Claude Code ..."
    npm install -g @anthropic-ai/claude-code 2>&1
fi

echo ">>> 清理旧环境变量 ..."
for var in ANTHROPIC_API_KEY ANTHROPIC_BASE_URL ANTHROPIC_AUTH_TOKEN ANTHROPIC_MODEL \
           OPENAI_API_KEY OPENAI_BASE_URL CLAUDE_CODE_DEFAULT_MODEL \
           DISABLE_AUTOUPDATER DISABLE_TELEMETRY; do
    sed -i "/^export ${var}=/d" ~/.bashrc 2>/dev/null || true
done

echo ">>> 写入 ~/.claude/settings.json ..."
mkdir -p ~/.claude
cat > ~/.claude/settings.json << 'SETTINGS_EOF'
{settings_json}
SETTINGS_EOF

echo ">>> 写入 ~/.claude.json ..."
cat > ~/.claude.json << 'CLAUDE_JSON_EOF'
{"hasCompletedOnboarding":true}
CLAUDE_JSON_EOF

echo ""
echo "============================================"
echo "  Claude Code 配置完成!"
echo "  在终端中运行 claude 即可使用"
echo "============================================"
echo ""
"""


@router.post("/instances/{uuid}/setup-claude", response_model=ClaudeSetupResponse)
async def setup_claude(
    uuid: str,
    body: ClaudeSetupRequest,
    user_id: int = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> ClaudeSetupResponse:
    if body.ssh_host and body.ssh_password:
        host = body.ssh_host
        port = body.ssh_port or 22
        password = body.ssh_password
    else:
        autodl_token = await _get_autodl_token(user_id, db)
        svc = _autodl_svc(autodl_token)
        try:
            snap = await svc.get_snapshot(uuid)
        except AutoDLError as exc:
            raise HTTPException(status_code=502, detail=exc.msg) from exc
        host = snap.get("proxy_host", "")
        port = snap.get("ssh_port", 22)
        password = snap.get("root_password", "")

    if not host or not password:
        raise HTTPException(status_code=400, detail="SSH info unavailable")
    if not body.api_key:
        raise HTTPException(status_code=400, detail="请填写 API Key")

    import json as _json

    # Build ~/.claude/settings.json env block
    settings_env: dict[str, str | int] = {}

    if body.provider_type == "anthropic":
        if body.base_url:
            settings_env["ANTHROPIC_BASE_URL"] = body.base_url
        settings_env["ANTHROPIC_AUTH_TOKEN"] = body.api_key
        if body.model:
            settings_env["ANTHROPIC_MODEL"] = body.model
            settings_env["ANTHROPIC_SMALL_FAST_MODEL"] = body.model
            settings_env["ANTHROPIC_DEFAULT_SONNET_MODEL"] = body.model
            settings_env["ANTHROPIC_DEFAULT_OPUS_MODEL"] = body.model
            settings_env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = body.model
    else:
        settings_env["OPENAI_API_KEY"] = body.api_key
        if body.base_url:
            settings_env["OPENAI_BASE_URL"] = body.base_url
        if body.model:
            settings_env["CLAUDE_CODE_DEFAULT_MODEL"] = f"openai/{body.model}"

    settings_env["API_TIMEOUT_MS"] = "3000000"
    settings_env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = 1
    settings_env["DISABLE_AUTOUPDATER"] = "1"
    settings_env["DISABLE_TELEMETRY"] = "1"

    if body.http_proxy:
        settings_env["HTTP_PROXY"] = body.http_proxy
        settings_env["HTTPS_PROXY"] = body.http_proxy

    for k, v in body.claude_settings_env.items():
        if k.isidentifier():
            settings_env[k] = v

    claude_settings = {
        "env": settings_env,
        "permissions": {
            "allow": ["Bash(*)", "Read(*)", "Write(*)", "Edit(*)"],
            "deny": [],
        },
    }

    settings_json_str = _json.dumps(claude_settings, ensure_ascii=False, indent=2)

    # Build proxy block for npm install phase
    proxy_lines: list[str] = []
    if body.http_proxy:
        proxy_lines.append(f'export HTTP_PROXY="{body.http_proxy}"')
        proxy_lines.append(f'export HTTPS_PROXY="{body.http_proxy}"')

    script = _CLAUDE_INSTALL_SCRIPT.replace(
        "{settings_json}", settings_json_str
    ).replace(
        "{proxy_setup}", "\n".join(proxy_lines) if proxy_lines else "# no proxy"
    )

    try:
        async with asyncssh.connect(
            host, port=port, username="root", password=password, known_hosts=None
        ) as conn:
            logger.info("SSH connected to %s:%d, running setup...", host, port)
            result = await asyncio.wait_for(conn.run(script), timeout=300)
            output = (result.stdout or "") + (result.stderr or "")
            success = result.exit_status == 0
            logger.info("Setup exit_status=%d", result.exit_status)
    except asyncio.TimeoutError:
        return ClaudeSetupResponse(success=False, message="安装超时（5 分钟），请在终端中手动安装")
    except asyncssh.Error as exc:
        return ClaudeSetupResponse(success=False, message=f"SSH 连接错误: {exc}")
    except Exception as exc:
        logger.exception("Unexpected error during Claude setup")
        return ClaudeSetupResponse(success=False, message=f"未知错误: {exc}")

    msg = "Claude Code 配置完成！在终端中运行 claude 即可使用" if success else "安装失败，请查看输出日志"
    return ClaudeSetupResponse(success=success, message=msg, output=output[-3000:])
