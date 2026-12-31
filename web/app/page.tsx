"use client";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Chart } from "./Chart";
import { Markdown } from "./Markdown";
import type { Chart as ChartData, Intent } from "@/lib/types";

type Msg = {
  id: number; who: "you" | "bot"; text: string; chart?: ChartData | null; suggestions?: string[]; assumed?: string[];
  narrated?: boolean; refused?: boolean; viaModel?: boolean; error?: boolean; retry?: string;
};
type Info = { years: string[]; areas: Record<string, string[]>; profiles: number; first: string | null; last: string | null };

const STORE = "floatchat:v2";
const MAX = 300;

function starters(info: Info | null) {
  const ly = info?.years.at(-1) ?? "2025", fy = info?.years[0] ?? ly;
  return [
    { title: "Temperature", icon: "🌡️", items: [`Average temperature at 100 dbar in the Arabian Sea in ${ly}`, `Temperature trend ${fy} to ${ly} in the Bay of Bengal`, "Which month is the warmest in the Arabian Sea?"] },
    { title: "Salinity", icon: "🧂", items: [`Compare salinity in both seas in ${ly}`, "Seasonal cycle of salinity at the surface in the Bay of Bengal", `Salinity depth profile in the Arabian Sea in ${ly}`] },
    { title: "Suspicious readings", icon: "🔎", items: [`Suspicious readings in the Arabian Sea in ${ly}`, "Anomaly rate by year in both seas", `Compare both detectors in the Bay of Bengal in ${ly}`] },
    { title: "The data", icon: "🗂️", items: ["What data is loaded?", "What can you answer?"] },
  ];
}

export default function Page() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [context, setContext] = useState<Intent | null>(null);
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState<Info | null>(null);
  const [text, setText] = useState("");
  const [dark, setDark] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const seq = useRef(1);

  // restore the last conversation and theme, and load what data the site holds
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORE) ?? "null");
      if (saved?.messages?.length) { setMessages(saved.messages); setContext(saved.context ?? null); seq.current = Math.max(...saved.messages.map((m: Msg) => m.id)) + 1; }
    } catch { /* ignore a damaged save */ }
    setDark(document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches);
    fetch("/api/chat").then((r) => (r.ok ? r.json() : null)).then(setInfo).catch(() => {});
  }, []);
  useEffect(() => {
    try { localStorage.setItem(STORE, JSON.stringify({ messages: messages.slice(-30), context })); } catch { /* storage full or blocked */ }
    end.current?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "end" });
  }, [messages, context, busy]);
  // "/" jumps to the question box
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "/" && document.activeElement?.tagName !== "INPUT") { e.preventDefault(); input.current?.focus(); } };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);

  const ask = useCallback(async (question: string) => {
    question = question.trim();
    if (!question || busy) return;
    setText("");
    setMessages((m) => [...m, { id: seq.current++, who: "you", text: question }]);
    setBusy(true);
    try {
      const res = await fetch("/api/chat", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question, context }) });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) { setMessages((m) => [...m, { id: seq.current++, who: "bot", text: body.error ?? "Something went wrong.", error: true, retry: question }]); return; }
      if (body.context) setContext(body.context);
      setMessages((m) => [...m, { id: seq.current++, who: "bot", text: body.text, chart: body.chart, suggestions: body.suggestions, assumed: body.assumed, narrated: body.narrated, refused: body.refused, viaModel: body.understoodBy === "language model" }]);
    } catch {
      setMessages((m) => [...m, { id: seq.current++, who: "bot", text: "Could not reach the server.", error: true, retry: question }]);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  }, [busy, context]);

  const submit = (e: FormEvent) => { e.preventDefault(); void ask(text); };
  const lastQuestion = [...messages].reverse().find((m) => m.who === "you")?.text;
  const toggleTheme = () => {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("floatchat:theme", next); } catch { /* ignore */ }
    setDark(!dark);
  };
  const reset = () => { setMessages([]); setContext(null); input.current?.focus(); };
  const empty = messages.length === 0;
  const last = messages.at(-1);

  return (
    <div className="app">
      <header>
        <div className="brand"><span className="logo" aria-hidden>〰️</span><div><h1>FloatChat</h1><p>Argo float data · Arabian Sea &amp; Bay of Bengal</p></div></div>
        <div className="tools">
          {info && info.years.length > 0 && <span className="badge" title={`${info.profiles.toLocaleString("en-US")} profiles`}>{info.years[0]}–{info.years.at(-1)} · {info.profiles.toLocaleString("en-US")} profiles</span>}
          <button type="button" onClick={toggleTheme} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} title="Theme">{dark ? "☀️" : "🌙"}</button>
          {!empty && <button type="button" onClick={reset}>New chat</button>}
        </div>
      </header>

      <main>
        {empty && (
          <section className="welcome" aria-label="Get started">
            <h2>What would you like to know?</h2>
            <p>Ask in your own words, or start from one of these. Follow-up questions remember what you were just looking at.</p>
            <div className="cards">
              {starters(info).map((g) => (
                <div className="card" key={g.title}>
                  <h3><span aria-hidden>{g.icon}</span> {g.title}</h3>
                  {g.items.map((q) => <button key={q} type="button" className="prompt" onClick={() => ask(q)}>{q}</button>)}
                </div>
              ))}
            </div>
          </section>
        )}

        <div className="log" aria-live="polite">
          {messages.map((m) => (
            <article key={m.id} className={`msg ${m.who}${m.error ? " error" : ""}`}>
              {m.assumed && m.assumed.length > 0 && <p className="assumed">Assumed: {m.assumed.join(" · ")}</p>}
              <Markdown text={m.text} lead={m.chart ? <Chart chart={m.chart} /> : null} />
              {m.who === "bot" && !m.error && (
                <footer>
                  <span className="note">{m.refused ? "Not available" : m.narrated ? "Summary by a language model; every figure is checked against the data" : "Figures only"}{m.viaModel ? " · question interpreted by a language model" : ""}</span>
                  <button type="button" className="link" onClick={() => navigator.clipboard?.writeText(m.text.replace(/\*\*/g, ""))}>Copy</button>
                </footer>
              )}
              {m.retry && <button type="button" className="chip" onClick={() => ask(m.retry!)}>Try again</button>}
            </article>
          ))}
          {busy && <div className="msg bot typing" role="status" aria-label="Looking at the data"><span /><span /><span /></div>}
          {last?.who === "bot" && last.suggestions && !busy && (
            <div className="chips" aria-label="Suggested follow-up questions">{last.suggestions.map((s) => <button key={s} type="button" className="chip" onClick={() => ask(s)}>{s}</button>)}</div>
          )}
          <div ref={end} />
        </div>
      </main>

      <form onSubmit={submit}>
        <div className="field">
          <input ref={input} value={text} maxLength={MAX} autoFocus autoComplete="off" placeholder="Ask about temperature, salinity or suspicious readings…" aria-label="Your question"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "ArrowUp" && !text && lastQuestion) { e.preventDefault(); setText(lastQuestion); } if (e.key === "Escape") setText(""); }} />
          {text.length >= 240 && <span className={`count${text.length >= MAX ? " full" : ""}`}>{text.length}/{MAX}</span>}
        </div>
        <button className="send" disabled={busy || !text.trim()}>{busy ? "…" : "Ask"}</button>
        <p className="hint"><kbd>/</kbd> focus · <kbd>↑</kbd> last question · <kbd>Esc</kbd> clear</p>
      </form>
    </div>
  );
}
