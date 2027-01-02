import { answer, suggestionsFor } from "@/lib/answer";
import { smallTalk } from "@/lib/chitchat";
import { data } from "@/lib/data";
import { classify, hasKey, narrate } from "@/lib/llm";
import { allow } from "@/lib/limit";
import { MAX_QUESTION, parse, parseSlots, resolve, sanitize, type Resolved } from "@/lib/route";
import { loadedOf } from "@/lib/stats";
import type { Intent } from "@/lib/types";

export const runtime = "nodejs";

const NOT_UNDERSTOOD =
  "I couldn't match that to something I can answer from this data. I cover temperature and salinity (monthly values, trends, seasonal cycles, depth profiles, comparisons, warmest or saltiest month), suspicious readings, and what data is loaded. Try one of the suggestions below.";

// What the page shows in its header and uses to write example questions.
export async function GET() {
  const L = loadedOf(data);
  const years = [...new Set(Object.values(L.years).flat())].sort();
  return Response.json({ years, areas: L.years, profiles: data.status.profiles, first: data.status.first, last: data.status.last, language_model: hasKey() });
}

export async function POST(req: Request) {
  const client = (req.headers.get("x-forwarded-for") ?? "unknown").split(",")[0].trim();
  if (!allow(client)) return Response.json({ error: "Too many questions. Wait a minute." }, { status: 429 });
  let question = "", context: unknown = null;
  try {
    const body = await req.json();
    question = String(body?.question ?? "").trim();
    context = body?.context ?? null;
  } catch {
    return Response.json({ error: "Send JSON like {\"question\": \"...\"}." }, { status: 400 });
  }
  if (!question) return Response.json({ error: "Ask a question." }, { status: 400 });
  if (question.length > MAX_QUESTION) return Response.json({ error: `Keep questions under ${MAX_QUESTION} characters.` }, { status: 400 });

  const chat = smallTalk(question);
  if (chat) { // greetings, thanks and the like: answered without touching the data or the language model
    const starter: Intent = { topic: "stats", areas: [], years: [] };
    return Response.json({ text: chat, narrated: false, refused: false, suggestions: suggestionsFor(starter, data), understoodBy: "patterns" });
  }

  const loaded = loadedOf(data);
  let resolved: Resolved = parse(question, loaded, context);
  let understoodBy: "patterns" | "language model" = "patterns";
  if ("problem" in resolved && resolved.problem === "refuse") {
    // The patterns did not recognise it; let the model suggest a reading, which is validated like any input.
    const slots = sanitize(await classify(question, loaded), loaded);
    if (slots?.topic) { resolved = resolve({ slots, followUp: false }, sanitize(context, loaded), loaded); understoodBy = "language model"; }
  }
  if ("problem" in resolved) {
    const text = resolved.problem === "refuse" ? NOT_UNDERSTOOD : resolved.problem;
    const fallback: Intent = { topic: "stats", areas: [], years: [] };
    return Response.json({ text, narrated: false, refused: true, suggestions: suggestionsFor(fallback, data) });
  }
  const result = answer(resolved.intent, data, resolved.assumed);
  let text = result.text;
  let narrated = false;
  if (result.evidence) {
    const reply = await narrate(question, result.evidence);
    if (reply) { text = `${reply}\n\n${result.text}`; narrated = true; } // figures stay under the prose so it can be checked
  }
  return Response.json({ text, narrated, refused: result.refused ?? false, chart: result.chart ?? null, suggestions: result.suggestions,
    context: result.context, assumed: result.assumed ?? [], understoodBy });
}
