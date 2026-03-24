import client from "../client";

export async function submitReview(paperTitle: string, content: string, rubric = "default") {
  const { data } = await client.post("/review", { paper_title: paperTitle, content, rubric });
  return data;
}
