import { answer } from "@/lib/answer";
import { data } from "@/lib/data";
import { narrate } from "@/lib/gemini";
import { allow } from "@/lib/limit";
import { MAX_QUESTION, parse } from "@/lib/route";

export const runtime = "nodejs";

export async function POST(req: Request) {
  const client = (req.headers.get("x-forwarded-for") ?? "unknown").split(",")[0].trim();
  if (!allow(client)) return Response.json({ error: "Too many questions. Wait a minute." }, { status: 429 });
  let question = "";
  try {
    question = String((await req.json())?.question ?? "").trim();
  } catch {
    return Response.json({ error: "Send JSON like {\"question\": \"...\"}." }, { status: 400 });
  }
  if (!question) return Response.json({ error: "Ask a question." }, { status: 400 });
  if (question.length > MAX_QUESTION) return Response.json({ error: `Keep questions under ${MAX_QUESTION} characters.` }, { status: 400 });

  const result = answer(parse(question), data);
  let text = result.text;
  let narrated = false;
  if (result.evidence) {
    const reply = await narrate(question, result.evidence);
    if (reply) { text = `${reply}\n\n${result.text}`; narrated = true; } // figures stay under the prose so it can be checked
  }
  return Response.json({ text, narrated, refused: result.refused ?? false });
}
