from app.core.config import settings


class PlottingService:
    async def generate(self, prompt: str, style: str) -> str:
        # Placeholder: integrate Gemini image generation SDK here.
        style_prompt = f"[{style}] {prompt}"
        return f"https://example.com/generated?prompt={style_prompt}&provider=gemini&key={bool(settings.gemini_api_key)}"
