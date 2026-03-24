import client from "../client";

export async function generatePlot(prompt: string, style = "paper") {
  const { data } = await client.post("/plotting/generate", { prompt, style });
  return data;
}
