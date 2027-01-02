import type { Chart, Intent } from "./types";

export type Msg = {
  id: number; who: "you" | "bot"; text: string; chart?: Chart | null; suggestions?: string[]; assumed?: string[];
  narrated?: boolean; refused?: boolean; viaModel?: boolean; error?: boolean; retry?: string;
};
export type Convo = { id: string; title: string; created: number; updated: number; messages: Msg[]; context: Intent | null };

export const KEY = "floatchat:v3";
export const LEGACY_KEY = "floatchat:v2"; // the single saved conversation of the first version
export const MAX_CONVOS = 50;
export const MAX_MSGS = 80;
const TITLE_MAX = 44;

export const newId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);

export function titleOf(question: string): string {
  const t = question.replace(/\s+/g, " ").trim();
  return t.length > TITLE_MAX ? `${t.slice(0, TITLE_MAX - 1).trimEnd()}…` : t || "New chat";
}

export function newConvo(id = newId(), now = Date.now()): Convo {
  return { id, title: "New chat", created: now, updated: now, messages: [], context: null };
}

const isMsg = (m: unknown): m is Msg => {
  const x = m as Msg;
  return !!x && typeof x === "object" && typeof x.id === "number" && (x.who === "you" || x.who === "bot") && typeof x.text === "string";
};
const isConvo = (c: unknown): c is Convo => {
  const x = c as Convo;
  return !!x && typeof x === "object" && typeof x.id === "string" && typeof x.title === "string" && typeof x.updated === "number" && Array.isArray(x.messages);
};

/** Reads the saved chats. A damaged save gives an empty list; the first version's single chat is carried over. */
export function parseStore(raw: string | null, legacy: string | null = null, now = Date.now()): Convo[] {
  try {
    const saved = JSON.parse(raw ?? "null");
    if (Array.isArray(saved)) {
      return saved.filter(isConvo)
        .map((c) => ({ ...c, created: typeof c.created === "number" ? c.created : c.updated, messages: c.messages.filter(isMsg), context: c.context ?? null }))
        .sort((a, b) => b.updated - a.updated);
    }
  } catch { /* fall through to the old format */ }
  try {
    const old = JSON.parse(legacy ?? "null");
    const messages = Array.isArray(old?.messages) ? old.messages.filter(isMsg) : [];
    if (messages.length) {
      const first = messages.find((m: Msg) => m.who === "you")?.text ?? "";
      return [{ id: newId(), title: titleOf(first), created: now, updated: now, messages, context: old.context ?? null }];
    }
  } catch { /* nothing usable */ }
  return [];
}

/** What is written to storage: newest chats first, with a cap on how many chats and messages are kept. */
export function serialise(convos: Convo[]): string {
  const kept = [...convos].sort((a, b) => b.updated - a.updated).slice(0, MAX_CONVOS)
    .map((c) => ({ ...c, messages: c.messages.slice(-MAX_MSGS) }));
  return JSON.stringify(kept);
}

export function groupByDay(convos: Convo[], now = Date.now()): { label: string; items: Convo[] }[] {
  const startOf = (t: number) => { const d = new Date(t); d.setHours(0, 0, 0, 0); return d.getTime(); };
  const today = startOf(now), DAY = 86_400_000;
  const buckets = [
    { label: "Today", items: [] as Convo[] }, { label: "Yesterday", items: [] as Convo[] },
    { label: "Previous 7 days", items: [] as Convo[] }, { label: "Older", items: [] as Convo[] },
  ];
  for (const c of [...convos].sort((a, b) => b.updated - a.updated)) {
    const day = startOf(c.updated);
    (day >= today ? buckets[0] : day >= today - DAY ? buckets[1] : day >= today - 7 * DAY ? buckets[2] : buckets[3]).items.push(c);
  }
  return buckets.filter((b) => b.items.length);
}

/** Chats whose title or any message contains every word typed. */
export function searchConvos(convos: Convo[], query: string): Convo[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return convos;
  return convos.filter((c) => {
    const hay = `${c.title}\n${c.messages.map((m) => m.text).join("\n")}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  });
}
