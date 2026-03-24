import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.core.database import SessionLocal
from app.core.deps import get_current_user_id
from app.schemas.assistant import AssistantMessageRequest
from app.services.assistant_service import AssistantService, RetrievalParams

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assistant", tags=["assistant"])
assistant_service = AssistantService()


@router.post("/chat/stream")
async def chat_stream(
    payload: AssistantMessageRequest,
    user_id: int = Depends(get_current_user_id),
) -> StreamingResponse:

    params = RetrievalParams(
        abstract_threshold=payload.abstract_threshold,
        chunk_threshold=payload.chunk_threshold,
        abstract_top_k=payload.abstract_top_k,
        chunk_top_k=payload.chunk_top_k,
        rerank_top_n=payload.rerank_top_n,
        max_context_chunks=payload.max_context_chunks,
        max_selected_literature=payload.max_selected_literature,
    )

    logger.info("[SSE] chat_stream endpoint called, query=%s", payload.query[:40])

    async def event_gen():
        t0 = time.time()
        token_count = 0
        logger.info("[SSE] event_gen started at %.3f", t0)
        async with SessionLocal() as db:
            try:
                async for event in assistant_service.ask_stream(
                    db=db,
                    user_id=user_id,
                    project_id=payload.project_id,
                    query=payload.query,
                    conversation_id=payload.conversation_id,
                    params=params,
                    llm_model=payload.llm_model or None,
                ):
                    evt_type = event.get("type")
                    elapsed = time.time() - t0

                    if evt_type == "step":
                        data = {"type": "step", "step": event["step"], "message": event["message"]}
                        logger.info("[SSE] +%.1fs yield step=%s", elapsed, event["step"])
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

                    elif evt_type == "meta":
                        retrieval = event["retrieval"]
                        data = {
                            "type": "meta",
                            "conversation_id": event["conversation_id"],
                            "conversation_title": event["conversation_title"],
                            "project_name": event.get("project_name", ""),
                            "retrieval": retrieval.model_dump() if hasattr(retrieval, "model_dump") else retrieval,
                        }
                        logger.info("[SSE] +%.1fs yield meta (conv=%s)", elapsed, event["conversation_id"])
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

                    elif evt_type == "token":
                        token_count += 1
                        data = {"type": "token", "content": event["content"]}
                        if token_count <= 3 or token_count % 50 == 0:
                            logger.info("[SSE] +%.1fs yield token#%d", elapsed, token_count)
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

                    elif evt_type == "done":
                        data = {
                            "type": "done",
                            "model": event["model"],
                            "answer": event["answer"],
                            "conversation_id": event.get("conversation_id"),
                            "conversation_title": event.get("conversation_title"),
                        }
                        logger.info("[SSE] +%.1fs yield done (tokens=%d)", elapsed, token_count)
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

                    elif evt_type == "error":
                        data = {"type": "error", "message": event.get("message", "unknown")}
                        logger.warning("[SSE] +%.1fs yield error: %s", elapsed, event.get("message"))
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            except ValueError as exc:
                logger.warning("[SSE] Stream ValueError: %s", exc)
                error_data = {"type": "error", "message": str(exc)}
                yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
            except Exception as exc:
                logger.exception("[SSE] Stream error")
                error_data = {"type": "error", "message": f"内部错误: {exc}"}
                yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"

        logger.info("[SSE] event_gen finished, total=%.1fs tokens=%d", time.time() - t0, token_count)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
