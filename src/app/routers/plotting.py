from fastapi import APIRouter

from app.schemas.plotting import PlotGenerateRequest, PlotGenerateResponse
from app.services.plotting_service import PlottingService

router = APIRouter(prefix="/plotting", tags=["plotting"])
plotting_service = PlottingService()


@router.post("/generate", response_model=PlotGenerateResponse)
async def generate_plot(payload: PlotGenerateRequest) -> PlotGenerateResponse:
    image_url = await plotting_service.generate(payload.prompt, payload.style)
    return PlotGenerateResponse(image_url=image_url)
