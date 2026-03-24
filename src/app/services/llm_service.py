import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings
from app.paper_agent_parser import PaperAgentParser

logger = logging.getLogger(__name__)


@dataclass
class ToolChatResult:
    """非流式 chat.completions 解析结果（含 function calling）。"""

    content: str | None
    tool_calls: list[dict[str, Any]]
    finish_reason: str | None
    raw_message: dict[str, Any]
    usage: dict[str, int] | None

_STREAM_TIMEOUT = httpx.Timeout(connect=30.0, read=300.0, write=30.0, pool=30.0)


class LLMService:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.llm_base_url).rstrip("/")
        self.api_key = api_key or settings.llm_api_key
        self.model = model or settings.llm_model

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _build_payload(self, prompt: str, system_prompt: str, stream: bool = False) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.3,
            "stream": stream,
        }

    # ── simple prompt helpers (existing) ───────────────────────

    async def chat(self, prompt: str, system_prompt: str = "You are a helpful research assistant.") -> str:
        if not self.api_key:
            return "LLM API key is not configured."

        payload = self._build_payload(prompt, system_prompt, stream=False)
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", json=payload, headers=self._headers()
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def chat_stream(self, prompt: str, system_prompt: str = "You are a helpful research assistant.") -> AsyncIterator[str]:
        """Yield content tokens from a streaming chat completion."""
        if not self.api_key:
            yield "LLM API key is not configured."
            return

        payload = self._build_payload(prompt, system_prompt, stream=True)
        async for token in self._iter_sse(payload):
            yield token

    # ── messages-list helpers (for agent) ──────────────────────

    @staticmethod
    def parse_tool_arguments(arguments: str) -> dict[str, Any]:
        s = (arguments or "").strip()
        if not s:
            return {}
        parsed = PaperAgentParser.extract_json_object(s)
        if parsed is not None:
            return parsed
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return {"raw": s}

    async def chat_messages_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        temperature: float = 0.3,
        tool_choice: str | dict[str, Any] | None = "auto",
    ) -> ToolChatResult:
        """非流式请求，解析 assistant 的 content 与 tool_calls。"""
        if not self.api_key:
            return ToolChatResult(
                content="LLM API key is not configured.",
                tool_calls=[],
                finish_reason="stop",
                raw_message={"role": "assistant", "content": "LLM API key is not configured."},
                usage=None,
            )
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
            "tools": tools,
        }
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", json=payload, headers=self._headers()
            )
            resp.raise_for_status()
            data = resp.json()
        choice = data.get("choices", [{}])[0]
        msg = choice.get("message") or {}
        finish = choice.get("finish_reason")
        usage_raw = data.get("usage")
        usage: dict[str, int] | None = None
        if isinstance(usage_raw, dict):
            usage = {
                "prompt_tokens": int(usage_raw.get("prompt_tokens", 0) or 0),
                "completion_tokens": int(usage_raw.get("completion_tokens", 0) or 0),
            }
        raw_calls = msg.get("tool_calls")
        tool_calls: list[dict[str, Any]] = []
        if isinstance(raw_calls, list):
            for tc in raw_calls:
                if not isinstance(tc, dict):
                    continue
                fn = tc.get("function")
                if not isinstance(fn, dict):
                    continue
                tid = tc.get("id") or ""
                name = (fn.get("name") or "").strip()
                args_str = fn.get("arguments")
                if not isinstance(args_str, str):
                    args_str = json.dumps(args_str, ensure_ascii=False) if args_str is not None else "{}"
                tool_calls.append({
                    "id": str(tid),
                    "type": tc.get("type") or "function",
                    "function": {"name": name, "arguments": args_str},
                })
        content = msg.get("content")
        if content is not None and not isinstance(content, str):
            content = str(content)
        return ToolChatResult(
            content=content,
            tool_calls=tool_calls,
            finish_reason=str(finish) if finish is not None else None,
            raw_message=dict(msg),
            usage=usage,
        )

    async def chat_messages(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        """Non-streaming completion from a full messages list."""
        if not self.api_key:
            return "LLM API key is not configured."
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", json=payload, headers=self._headers()
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def chat_messages_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Streaming completion from a full messages list."""
        if not self.api_key:
            yield "LLM API key is not configured."
            return
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        async for token in self._iter_sse(payload):
            yield token

    # ── shared SSE iterator ────────────────────────────────────

    async def _iter_sse(self, payload: dict[str, Any]) -> AsyncIterator[str]:
        async with httpx.AsyncClient(timeout=_STREAM_TIMEOUT) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers(),
            ) as resp:
                resp.raise_for_status()
                buffer = b""
                async for raw_bytes in resp.aiter_bytes():
                    buffer += raw_bytes
                    while b"\n" in buffer:
                        line_bytes, buffer = buffer.split(b"\n", 1)
                        line = line_bytes.decode("utf-8", errors="replace").strip()
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            return
                        try:
                            chunk_data = json.loads(data_str)
                            delta = chunk_data.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content")
                            if content:
                                yield content
                        except (json.JSONDecodeError, IndexError, KeyError):
                            continue

    # ── Messages-based API (for multi-turn / agent use) ──────────

    async def chat_with_messages(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        if not self.api_key:
            return "LLM API key is not configured."

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", json=payload, headers=headers
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    async def chat_with_messages_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        if not self.api_key:
            yield "LLM API key is not configured."
            return

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=_STREAM_TIMEOUT) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            ) as resp:
                resp.raise_for_status()
                buffer = b""
                async for raw_bytes in resp.aiter_bytes():
                    buffer += raw_bytes
                    while b"\n" in buffer:
                        line_bytes, buffer = buffer.split(b"\n", 1)
                        line = line_bytes.decode("utf-8", errors="replace").strip()
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            return
                        try:
                            chunk_data = json.loads(data_str)
                            delta = chunk_data.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content")
                            if content:
                                yield content
                        except (json.JSONDecodeError, IndexError, KeyError):
                            continue
