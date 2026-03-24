from app.schemas.review import ReviewResponse
from app.services.llm_service import LLMService


class ReviewService:
    def __init__(self) -> None:
        self.llm = LLMService()

    async def review(self, paper_title: str, content: str, rubric: str) -> ReviewResponse:
        prompt = (
            f"请作为顶会审稿人，审稿标准: {rubric}\n"
            f"论文标题: {paper_title}\n"
            "请输出: 总分(1-10)、总结、可执行修改建议。\n"
            f"论文内容:\n{content[:8000]}"
        )
        answer = await self.llm.chat(prompt)
        return ReviewResponse(score_overall=8, summary=answer[:500], suggestions=answer[500:1500] or answer)
