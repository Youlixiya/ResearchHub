"""Yjs collaboration service.

Manages real-time collaborative editing via WebSocket.
Each file gets a "room" identified by file_id. The service:
- Relays Yjs sync messages between connected clients
- Maintains a server-side pycrdt Doc for each active room
- Periodically persists document content back to the database
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field

from fastapi import WebSocket, WebSocketDisconnect
from pycrdt import Doc, Text

from app.core.database import SessionLocal
from app.models.paper import PaperFile

logger = logging.getLogger(__name__)

MSG_SYNC = 0
MSG_AWARENESS = 1
SYNC_STEP1 = 0
SYNC_STEP2 = 1
SYNC_UPDATE = 2

PERSIST_INTERVAL_SEC = 30


def _write_var_uint(n: int) -> bytes:
    buf = bytearray()
    while n > 0x7F:
        buf.append(0x80 | (n & 0x7F))
        n >>= 7
    buf.append(n & 0x7F)
    return bytes(buf)


def _read_var_uint(data: bytes, offset: int) -> tuple[int, int]:
    n = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        n |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            break
        shift += 7
    return n, offset


def _read_var_bytes(data: bytes, offset: int) -> tuple[bytes, int]:
    length, offset = _read_var_uint(data, offset)
    return data[offset : offset + length], offset + length


@dataclass
class Client:
    ws: WebSocket
    user_id: int
    user_name: str = ""
    user_color: str = "#1E40AF"
    readonly: bool = False


@dataclass
class Room:
    file_id: int
    doc: Doc = field(default_factory=Doc)
    clients: dict[int, Client] = field(default_factory=dict)
    awareness_data: dict[int, bytes] = field(default_factory=dict)
    last_persist: float = 0.0
    dirty: bool = False
    _next_id: int = 0

    def alloc_id(self) -> int:
        self._next_id += 1
        return self._next_id


class YjsService:
    def __init__(self) -> None:
        self._rooms: dict[int, Room] = {}
        self._task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        self._running = True
        self._task = asyncio.create_task(self._persist_loop())
        logger.info("[YjsService] started")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        for room in list(self._rooms.values()):
            await self._save_room(room)
        logger.info("[YjsService] stopped, persisted all rooms")

    # ── persistence ──────────────────────────────────

    async def _persist_loop(self) -> None:
        while self._running:
            await asyncio.sleep(PERSIST_INTERVAL_SEC)
            for room in list(self._rooms.values()):
                if room.dirty:
                    await self._save_room(room)

    async def _save_room(self, room: Room) -> None:
        try:
            ytext: Text = room.doc.get("codemirror", type=Text)
            content = str(ytext)
            async with SessionLocal() as db:
                f = await db.get(PaperFile, room.file_id)
                if f:
                    f.content = content
                    await db.commit()
            room.dirty = False
            room.last_persist = time.time()
            logger.debug("[YjsService] persisted file_id=%d", room.file_id)
        except Exception:
            logger.exception("[YjsService] persist error file_id=%d", room.file_id)

    async def _init_room(self, file_id: int) -> Room:
        if file_id in self._rooms:
            return self._rooms[file_id]

        room = Room(file_id=file_id)
        room.doc["codemirror"] = Text()
        ytext: Text = room.doc.get("codemirror", type=Text)

        async with SessionLocal() as db:
            f = await db.get(PaperFile, file_id)
            if f and f.content:
                with room.doc.transaction():
                    ytext += f.content

        room.last_persist = time.time()
        self._rooms[file_id] = room
        logger.info("[YjsService] room created file_id=%d", file_id)
        return room

    # ── connection handling ──────────────────────────

    async def handle_connection(
        self,
        ws: WebSocket,
        file_id: int,
        user_id: int,
        user_name: str = "",
        user_color: str = "#1E40AF",
        readonly: bool = False,
    ) -> None:
        room = await self._init_room(file_id)
        cid = room.alloc_id()
        client = Client(
            ws=ws, user_id=user_id,
            user_name=user_name, user_color=user_color,
            readonly=readonly,
        )
        room.clients[cid] = client

        try:
            while True:
                raw = await ws.receive_bytes()
                await self._on_message(room, cid, raw)
        except WebSocketDisconnect:
            pass
        except Exception:
            logger.exception("[YjsService] ws error file_id=%d", file_id)
        finally:
            room.clients.pop(cid, None)
            room.awareness_data.pop(cid, None)
            if not room.clients:
                await self._save_room(room)
                del self._rooms[file_id]
                logger.info("[YjsService] room closed file_id=%d", file_id)

    async def _on_message(self, room: Room, sender: int, data: bytes) -> None:
        if len(data) < 1:
            return

        msg_type = data[0]

        if msg_type == MSG_SYNC:
            await self._on_sync(room, sender, data)
        elif msg_type == MSG_AWARENESS:
            room.awareness_data[sender] = data
            await self._broadcast(room, data, exclude=sender)

    async def _on_sync(self, room: Room, sender: int, data: bytes) -> None:
        if len(data) < 2:
            return

        sync_type = data[1]

        if sync_type == SYNC_STEP1:
            sv, _ = _read_var_bytes(data, 2)
            try:
                update = room.doc.get_update(sv)
            except Exception:
                update = room.doc.get_update()
            reply = bytearray([MSG_SYNC, SYNC_STEP2])
            reply.extend(_write_var_uint(len(update)))
            reply.extend(update)
            client = room.clients.get(sender)
            if client:
                await client.ws.send_bytes(bytes(reply))
            for cid, aw_data in room.awareness_data.items():
                if client:
                    try:
                        await client.ws.send_bytes(aw_data)
                    except Exception:
                        pass

        elif sync_type in (SYNC_STEP2, SYNC_UPDATE):
            client = room.clients.get(sender)
            if client and client.readonly:
                return

            update, _ = _read_var_bytes(data, 2)
            try:
                room.doc.apply_update(update)
                room.dirty = True
            except Exception:
                logger.exception("[YjsService] apply_update error")
                return

            fwd = bytearray([MSG_SYNC, SYNC_UPDATE])
            fwd.extend(_write_var_uint(len(update)))
            fwd.extend(update)
            await self._broadcast(room, bytes(fwd), exclude=sender)

    async def _broadcast(self, room: Room, data: bytes, exclude: int = -1) -> None:
        for cid, client in room.clients.items():
            if cid == exclude:
                continue
            try:
                await client.ws.send_bytes(data)
            except Exception:
                pass

    # ── public queries ───────────────────────────────

    def get_room_users(self, file_id: int) -> list[dict]:
        room = self._rooms.get(file_id)
        if not room:
            return []
        return [
            {"user_id": c.user_id, "user_name": c.user_name, "user_color": c.user_color}
            for c in room.clients.values()
        ]


yjs_service = YjsService()
