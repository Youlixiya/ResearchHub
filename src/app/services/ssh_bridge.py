"""WebSocket-to-SSH bridge using asyncssh.

Accepts a FastAPI WebSocket, opens an SSH connection to an AutoDL instance,
and bidirectionally forwards data between the two.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import asyncssh
from fastapi import WebSocket

logger = logging.getLogger(__name__)

DEFAULT_TERM = "xterm-256color"
DEFAULT_COLS = 120
DEFAULT_ROWS = 30


class SSHBridge:
    """Manages a single WebSocket <-> SSH session."""

    def __init__(
        self,
        websocket: WebSocket,
        host: str,
        port: int,
        username: str,
        password: str,
    ):
        self.ws = websocket
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self._conn: asyncssh.SSHClientConnection | None = None
        self._process: asyncssh.SSHClientProcess | None = None
        self._closed = False

    async def run(self) -> None:
        try:
            self._conn = await asyncssh.connect(
                self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                known_hosts=None,
            )
            self._process = await self._conn.create_process(
                term_type=DEFAULT_TERM,
                term_size=(DEFAULT_COLS, DEFAULT_ROWS),
            )

            await asyncio.gather(
                self._ws_to_ssh(),
                self._ssh_to_ws(),
            )
        except asyncssh.PermissionDenied:
            await self._send_ws(
                "\r\n\x1b[31mSSH authentication failed. "
                "The instance may have been restarted — credentials may have changed.\x1b[0m\r\n"
            )
        except asyncssh.Error as exc:
            await self._send_ws(f"\r\n\x1b[31mSSH error: {exc}\x1b[0m\r\n")
        except Exception as exc:
            logger.exception("SSH bridge unexpected error")
            await self._send_ws(f"\r\n\x1b[31mUnexpected error: {exc}\x1b[0m\r\n")
        finally:
            await self.close()

    async def _ws_to_ssh(self) -> None:
        """Forward WebSocket messages to SSH stdin."""
        try:
            while not self._closed:
                raw = await self.ws.receive_text()
                msg = self._try_parse_control(raw)
                if msg is not None:
                    continue
                if self._process and self._process.stdin:
                    self._process.stdin.write(raw)
        except Exception:
            pass

    async def _ssh_to_ws(self) -> None:
        """Forward SSH stdout to WebSocket."""
        try:
            assert self._process is not None
            assert self._process.stdout is not None
            while not self._closed:
                data = await self._process.stdout.read(4096)
                if not data:
                    break
                await self._send_ws(data)
        except Exception:
            pass

    def _try_parse_control(self, raw: str) -> dict[str, Any] | None:
        """Handle JSON control messages (e.g. terminal resize)."""
        try:
            msg = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None

        if not isinstance(msg, dict):
            return None

        if msg.get("type") == "resize":
            cols = int(msg.get("cols", DEFAULT_COLS))
            rows = int(msg.get("rows", DEFAULT_ROWS))
            if self._process:
                self._process.change_terminal_size(cols, rows)
            return msg

        return None

    async def _send_ws(self, data: str) -> None:
        try:
            if not self._closed:
                await self.ws.send_text(data)
        except Exception:
            pass

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._process:
            self._process.close()
        if self._conn:
            self._conn.close()
