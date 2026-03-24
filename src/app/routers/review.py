from fastapi import APIRouter

from app.schemas.review import ReviewRequest, ReviewResponse
from app.services.review_service import ReviewService

router = APIRouter(prefix="/review", tags=["review"])
review_service = ReviewService()


@router.post("/", response_model=ReviewResponse)
async def review_paper(payload: ReviewRequest) -> ReviewResponse:
    return await review_service.review(payload.paper_title, payload.content, payload.rubric)
