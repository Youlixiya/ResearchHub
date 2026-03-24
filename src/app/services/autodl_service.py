"""Client wrapper for the AutoDL container-instance Pro API."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class AutoDLError(Exception):
    def __init__(self, code: str, msg: str, status_code: int = 500):
        self.code = code
        self.msg = msg
        self.status_code = status_code
        super().__init__(f"AutoDL API error [{code}]: {msg}")


class AutoDLService:
    def __init__(self, token: str):
        self.token = token
        self.base = settings.autodl_api_base.rstrip("/")

    def _headers(self) -> dict[str, str]:
        return {"Authorization": self.token, "Content-Type": "application/json"}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base}{path}"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.request(
                method,
                url,
                headers=self._headers(),
                json=json_body or {},
            )
            resp.raise_for_status()
            data = resp.json()

        if data.get("code") != "Success":
            raise AutoDLError(
                code=data.get("code", "Unknown"),
                msg=data.get("msg", ""),
            )
        return data

    # ── Instance CRUD ──

    async def list_instances(
        self, page_index: int = 1, page_size: int = 20
    ) -> dict[str, Any]:
        result = await self._request(
            "POST",
            "/api/v1/dev/instance/pro/list",
            json_body={"page_index": page_index, "page_size": page_size},
        )
        return result.get("data", {})

    async def create_instance(
        self,
        gpu_spec_uuid: str,
        image_uuid: str,
        req_gpu_amount: int = 1,
        cuda_v_from: int = 118,
        expand_system_disk_by_gb: int = 0,
        data_center_list: list[str] | None = None,
        instance_name: str = "",
    ) -> str:
        body: dict[str, Any] = {
            "gpu_spec_uuid": gpu_spec_uuid,
            "image_uuid": image_uuid,
            "req_gpu_amount": req_gpu_amount,
            "cuda_v_from": cuda_v_from,
            "expand_system_disk_by_gb": expand_system_disk_by_gb,
        }
        if data_center_list:
            body["data_center_list"] = data_center_list
        if instance_name:
            body["instance_name"] = instance_name

        result = await self._request("POST", "/api/v1/dev/instance/pro/create", json_body=body)
        return result.get("data", "")

    # ── Instance status / details ──

    async def get_status(self, instance_uuid: str) -> str:
        result = await self._request(
            "GET",
            "/api/v1/dev/instance/pro/status",
            json_body={"instance_uuid": instance_uuid},
        )
        return result.get("data", "unknown")

    async def get_snapshot(self, instance_uuid: str) -> dict[str, Any]:
        result = await self._request(
            "GET",
            "/api/v1/dev/instance/pro/snapshot",
            json_body={"instance_uuid": instance_uuid},
        )
        return result.get("data", {})

    # ── Power management ──

    async def power_on(self, instance_uuid: str, payload: str = "gpu") -> None:
        await self._request(
            "POST",
            "/api/v1/dev/instance/pro/power_on",
            json_body={"instance_uuid": instance_uuid, "payload": payload},
        )

    async def power_off(self, instance_uuid: str) -> None:
        await self._request(
            "POST",
            "/api/v1/dev/instance/pro/power_off",
            json_body={"instance_uuid": instance_uuid},
        )

    async def release(self, instance_uuid: str) -> None:
        await self._request(
            "POST",
            "/api/v1/dev/instance/pro/release",
            json_body={"instance_uuid": instance_uuid},
        )
