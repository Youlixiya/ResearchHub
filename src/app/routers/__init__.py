from fastapi import APIRouter

from app.routers.assistant import router as assistant_router
from app.routers.auth import router as auth_router
from app.routers.code_dev import router as code_dev_router
from app.routers.collaboration import router as collaboration_router
from app.routers.conversation import router as conversation_router
from app.routers.literature import router as literature_router
from app.routers.llm_models import router as llm_models_router
from app.routers.paper import router as paper_router
from app.routers.paper_agent import router as paper_agent_router
from app.routers.plotting import router as plotting_router
from app.routers.review import router as review_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(llm_models_router)
api_router.include_router(literature_router)
api_router.include_router(assistant_router)
api_router.include_router(conversation_router)
api_router.include_router(code_dev_router)
api_router.include_router(paper_router)
api_router.include_router(paper_agent_router)
api_router.include_router(collaboration_router)
api_router.include_router(plotting_router)
api_router.include_router(review_router)
