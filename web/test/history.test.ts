import { describe, expect, it } from "vitest";
import { groupByDay, MAX_CONVOS, MAX_MSGS, newConvo, parseStore, searchConvos, serialise, titleOf, type Convo, type Msg } from "../lib/history";

const msg = (id: number, who: "you" | "bot", text: string): Msg => ({ id, who, text });
const convo = (id: string, title: string, updated: number, messages: Msg[] = []): Convo => ({ id, title, created: updated, updated, messages, context: null });
const NOW = new Date(2026, 5, 15, 12, 0, 0).getTime();
const DAY = 86_400_000;

describe("titles", () => {
  it("uses the first question, tidied", () => expect(titleOf("  Average   temperature \n in 2023 ")).toBe("Average temperature in 2023"));
  it("shortens a long question", () => {
    const t = titleOf("Compare the salinity of the Arabian Sea and the Bay of Bengal at 200 dbar in 2023");
    expect(t.length).toBeLessThanOrEqual(44);
    expect(t.endsWith("…")).toBe(true);
  });
  it("falls back for empty text", () => expect(titleOf("   ")).toBe("New chat"));
});

describe("saving and loading", () => {
  it("round-trips chats, newest first", () => {
    const a = convo("a", "old", 1000, [msg(1, "you", "hi")]), b = convo("b", "new", 2000);
    expect(parseStore(serialise([a, b])).map((c) => c.id)).toEqual(["b", "a"]);
  });
  it("gives an empty list for nothing or for damage", () => {
    expect(parseStore(null)).toEqual([]);
    expect(parseStore("{not json")).toEqual([]);
    expect(parseStore('"text"')).toEqual([]);
  });
  it("drops malformed chats and messages but keeps the good ones", () => {
    const raw = JSON.stringify([{ id: "x" }, convo("ok", "ok", 5, [msg(1, "you", "q"), { id: "bad" } as unknown as Msg])]);
    const out = parseStore(raw);
    expect(out).toHaveLength(1);
    expect(out[0].messages).toHaveLength(1);
  });
  it("carries over the single chat of the first version", () => {
    const legacy = JSON.stringify({ messages: [msg(1, "you", "Average temperature in 2023"), msg(2, "bot", "ok")], context: { topic: "stats", areas: [], years: [] } });
    const out = parseStore(null, legacy, NOW);
    expect(out).toHaveLength(1);
    expect(out[0].title).toBe("Average temperature in 2023");
    expect(out[0].messages).toHaveLength(2);
  });
  it("ignores an empty legacy chat", () => expect(parseStore(null, JSON.stringify({ messages: [] }))).toEqual([]));
  it("caps how many chats and messages are kept", () => {
    const many = Array.from({ length: MAX_CONVOS + 5 }, (_, i) => convo(`c${i}`, "t", i));
    expect(parseStore(serialise(many))).toHaveLength(MAX_CONVOS);
    const long = convo("l", "t", 1, Array.from({ length: MAX_MSGS + 20 }, (_, i) => msg(i + 1, "you", "q")));
    const back = parseStore(serialise([long]))[0];
    expect(back.messages).toHaveLength(MAX_MSGS);
    expect(back.messages.at(-1)!.id).toBe(MAX_MSGS + 20);
  });
});

describe("history groups", () => {
  it("sorts chats into days", () => {
    const groups = groupByDay([
      convo("old", "o", NOW - 30 * DAY), convo("today", "t", NOW - 1000), convo("week", "w", NOW - 4 * DAY), convo("yest", "y", NOW - DAY),
    ], NOW);
    expect(groups.map((g) => g.label)).toEqual(["Today", "Yesterday", "Previous 7 days", "Older"]);
    expect(groups.map((g) => g.items[0].id)).toEqual(["today", "yest", "week", "old"]);
  });
  it("leaves out empty groups", () => expect(groupByDay([convo("a", "a", NOW)], NOW).map((g) => g.label)).toEqual(["Today"]));
});

describe("search", () => {
  const list = [convo("1", "Salinity trend", 1, [msg(1, "you", "Arabian Sea")]), convo("2", "Temperature", 2, [msg(1, "you", "Bay of Bengal 2023")])];
  it("returns everything for an empty search", () => expect(searchConvos(list, "  ")).toHaveLength(2));
  it("matches titles", () => expect(searchConvos(list, "salinity").map((c) => c.id)).toEqual(["1"]));
  it("matches message text and needs every word", () => {
    expect(searchConvos(list, "bengal").map((c) => c.id)).toEqual(["2"]);
    expect(searchConvos(list, "bengal 2024")).toEqual([]);
  });
});

describe("new chats", () => {
  it("start empty", () => {
    const c = newConvo("x", 5);
    expect(c).toMatchObject({ id: "x", title: "New chat", messages: [], context: null, created: 5, updated: 5 });
  });
});
