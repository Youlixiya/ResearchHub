import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import SessionLocal
from app.routers import api_router
from app.services.auth_service import AuthService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.core.database import Base, engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        await AuthService.ensure_default_admin(db)

    # Non-critical: Milvus
    try:
        from app.core.milvus import ensure_default_collection
        ensure_default_collection()
    except Exception:
        logger.warning("[Lifespan] Milvus init failed, vector search unavailable", exc_info=True)

    # Non-critical: paper templates
    try:
        async with SessionLocal() as db:
            from app.services.paper_service import PaperService
            await PaperService.seed_builtin_templates(db)
    except Exception:
        logger.warning("[Lifespan] Paper template seeding failed", exc_info=True)

    # Non-critical: Yjs service
    try:
        from app.services.yjs_service import yjs_service
        await yjs_service.start()
    except Exception:
        logger.warning("[Lifespan] YjsService start failed", exc_info=True)

    async def _defer_sync_llm_chat_models() -> None:
        await asyncio.sleep(2)
        try:
            from app.services.llm_model_catalog_service import LlmModelCatalogService

            async with SessionLocal() as db:
                n = await LlmModelCatalogService.sync_siliconflow_chat_models(db)
            if n >= 0:
                logger.info("[Lifespan] 硅基流动对话模型已同步: %s 条", n)
        except Exception:
            logger.warning("[Lifespan] 硅基流动对话模型同步失败（可稍后由 Celery Beat 重试）", exc_info=True)

    asyncio.create_task(_defer_sync_llm_chat_models())

    yield

    try:
        from app.services.yjs_service import yjs_service
        await yjs_service.stop()
    except Exception:
        logger.warning("[Lifespan] YjsService stop failed", exc_info=True)


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
