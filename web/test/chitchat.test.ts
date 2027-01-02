import { describe, expect, it } from "vitest";
import { smallTalk } from "../lib/chitchat";

describe("small talk", () => {
  it.each([
    "hi", "Hi!", "hey", "hello", "Hello there", "heyyy", "hiii", "hii", "helloooo", "yo", "good morning", "Good Evening!",
    "hey 👋", "namaste", "HELLO!!!", "hi floatchat",
  ])("greets back: %s", (q) => {
    const r = smallTalk(q);
    expect(r).toMatch(/argo|ocean|data|help|welcome/i);
  });

  it.each([
    ["how are you", /doing well|all good/i],
    ["hi, how are you?", /doing well|all good/i],
    ["what's up", /doing well|all good/i],
    ["thanks", /welcome|happy to help/i],
    ["Thank you so much!", /welcome|happy to help/i],
    ["thx", /welcome|happy to help/i],
    ["bye", /goodbye|see you/i],
    ["see you later", /goodbye|see you/i],
    ["who are you?", /FloatChat/],
    ["what is your name", /FloatChat/],
    ["are you a bot", /AI/],
    ["sorry", /no problem/i],
    ["ok", /glad|suggestion/i],
    ["cool!", /glad|suggestion/i],
    ["you're awesome", /kind|thank/i],
    ["are you there?", /here and working/i],
  ])("replies to %s", (q, expected) => {
    expect(smallTalk(q as string)).toMatch(expected as RegExp);
  });

  it("never states a data value", () => {
    for (const q of ["hi", "how are you", "who are you", "thanks", "bye"]) expect(smallTalk(q)).not.toMatch(/\d/);
  });

  it.each([
    "hi, what was the mean temperature in the Arabian Sea in 2023?",
    "hello compare salinity in both seas",
    "thanks, now show the trend for 2019 to 2025",
    "what data is loaded?",
    "temperature at 50 m",
    "help",
    "what can you do",
    "is the bay of bengal warmer than the arabian sea",
    "who measured this data",
    "",
    "   ",
    "x".repeat(200),
  ])("leaves real questions to the router: %s", (q) => {
    expect(smallTalk(q)).toBeNull();
  });
});
