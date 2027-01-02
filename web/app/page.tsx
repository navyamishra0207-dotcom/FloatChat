"use client";
import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Chart } from "./Chart";
import { Float } from "./Float";
import { Check, Copy, Menu, Moon, Retry, Send, Sun } from "./Icons";
import { Markdown } from "./Markdown";
import { Sidebar } from "./Sidebar";
import { smallTalk } from "@/lib/chitchat";
import { KEY, LEGACY_KEY, newConvo, newId, parseStore, serialise, titleOf, type Convo, type Msg } from "@/lib/history";

type Info = { years: string[]; areas: Record<string, string[]>; profiles: number; first: string | null; last: string | null };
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
  const [convos, setConvos] = useState<Convo[]>([]);
  const [activeId, setActiveId] = useState(() => newId());
  const [busyId, setBusyId] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [info, setInfo] = useState<Info | null>(null);
  const [text, setText] = useState("");
  const [dark, setDark] = useState(true);
  const [menu, setMenu] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const scroller = useRef<HTMLDivElement>(null);

  const current = convos.find((c) => c.id === activeId) ?? null;
  const messages = current?.messages ?? [];
  const busy = busyId === activeId;
  const empty = messages.length === 0;
  const last = messages.at(-1);

  // load saved chats (and the old single chat), the theme, and what data the site holds
  useEffect(() => {
    try { setConvos(parseStore(localStorage.getItem(KEY), localStorage.getItem(LEGACY_KEY))); } catch { /* storage blocked */ }
    setDark(document.documentElement.dataset.theme !== "light");
    setReady(true);
    fetch("/api/chat").then((r) => (r.ok ? r.json() : null)).then(setInfo).catch(() => {});
  }, []);
  useEffect(() => {
    if (!ready) return;
    try { localStorage.setItem(KEY, serialise(convos)); } catch { /* storage full or blocked */ }
  }, [convos, ready]);
  useEffect(() => {
    if (!messages.length) { scroller.current?.scrollTo({ top: 0 }); return; }
    end.current?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "end" });
  }, [messages.length, busy, activeId]);
  useEffect(() => { document.title = current && current.title !== "New chat" ? `${current.title} · FloatChat` : "FloatChat"; }, [current]);
  // "/" jumps to the question box
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      const tag = document.activeElement?.tagName;
      if (e.key === "/" && tag !== "INPUT" && tag !== "TEXTAREA") { e.preventDefault(); input.current?.focus(); }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);
  // the box grows with what is typed, up to about six lines
  useEffect(() => {
    const el = input.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [text]);

  const patch = (id: string, fn: (c: Convo) => Convo) => setConvos((all) => all.map((c) => (c.id === id ? fn(c) : c)));

  const ask = useCallback(async (raw: string) => {
    const question = raw.trim();
    if (!question || busyId) return;
    const id = activeId;
    const now = Date.now();
    const base = convos.find((c) => c.id === id) ?? newConvo(id, now);
    const seqOf = (c: Convo) => Math.max(0, ...c.messages.map((m) => m.id)) + 1;
    const add = (msg: Omit<Msg, "id">, extra: Partial<Convo> = {}) =>
      setConvos((all) => {
        const c = all.find((x) => x.id === id) ?? base;
        const next = { ...c, ...extra, updated: Date.now(), messages: [...c.messages, { ...msg, id: seqOf(c) } as Msg] };
        return all.some((x) => x.id === id) ? all.map((x) => (x.id === id ? next : x)) : [next, ...all];
      });
    setText("");
    // a chat is named after its first real question, not after "hey"
    add({ who: "you", text: question }, base.title === "New chat" && !smallTalk(question) ? { title: titleOf(question) } : {});
    setBusyId(id);
    try {
      const res = await fetch("/api/chat", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question, context: base.context }) });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) { add({ who: "bot", text: body.error ?? "Something went wrong.", error: true, retry: question }); return; }
      add({ who: "bot", text: body.text, chart: body.chart, suggestions: body.suggestions, assumed: body.assumed, narrated: body.narrated, refused: body.refused, viaModel: body.understoodBy === "language model" },
        body.context ? { context: body.context } : {});
    } catch {
      add({ who: "bot", text: "Could not reach the server.", error: true, retry: question });
    } finally {
      setBusyId(null);
      input.current?.focus();
    }
  }, [busyId, activeId, convos]);

  const submit = (e?: FormEvent) => { e?.preventDefault(); void ask(text); };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); }
    else if (e.key === "ArrowUp" && !text && lastQuestion) { e.preventDefault(); setText(lastQuestion); }
    else if (e.key === "Escape") setText("");
  };
  const lastQuestion = [...messages].reverse().find((m) => m.who === "you")?.text;

  const newChat = () => { setActiveId(newId()); setText(""); setMenu(false); input.current?.focus(); };
  const select = (id: string) => { setActiveId(id); setMenu(false); input.current?.focus(); };
  const remove = (id: string) => { setConvos((all) => all.filter((c) => c.id !== id)); if (id === activeId) setActiveId(newId()); };
  const toggleTheme = () => {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("floatchat:theme", next); } catch { /* ignore */ }
    setDark(!dark);
  };
  const copy = (m: Msg) => {
    void navigator.clipboard?.writeText(m.text.replace(/\*\*/g, ""));
    setCopied(m.id);
    setTimeout(() => setCopied((c) => (c === m.id ? null : c)), 1600);
  };

  return (
    <div className="shell">
      <Sidebar convos={convos} activeId={activeId} open={menu} dark={dark} busyId={busyId}
        onNew={newChat} onSelect={select} onRename={(id, title) => patch(id, (c) => ({ ...c, title }))}
        onDelete={remove} onClearAll={() => { setConvos([]); setActiveId(newId()); }} onTheme={toggleTheme} onClose={() => setMenu(false)} />

      <div className="main">
        <div className="sea" aria-hidden><i /><i /><i /><b /><b /><b /><b /></div>
        <header className="top">
          <button type="button" className="icon-btn only-small" onClick={() => setMenu(true)} aria-label="Open menu"><Menu /></button>
          <h1>{current && current.title !== "New chat" ? current.title : "FloatChat"}</h1>
          <div className="top-right">
            {info && info.years.length > 0 && <span className="badge" title={`${info.profiles.toLocaleString("en-US")} profiles`}>Argo · {info.years[0]}–{info.years.at(-1)} · {info.profiles.toLocaleString("en-US")} profiles</span>}
            <button type="button" className="icon-btn only-wide" onClick={toggleTheme} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} title="Theme">{dark ? <Sun /> : <Moon />}</button>
          </div>
        </header>

        <div className="scroller" ref={scroller}>
          <div className="thread">
            {empty && (
              <section className="welcome" aria-label="Get started">
                <Float size={84} className="bob" />
                <h2>What would you like to know about the ocean?</h2>
                <p>Ask in your own words about Argo float data in the Arabian Sea and the Bay of Bengal. Follow-up questions remember what you were just looking at.</p>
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
                  {m.who === "bot" && <span className="avatar" aria-hidden><Float size={22} /></span>}
                  <div className="bubble">
                    {m.assumed && m.assumed.length > 0 && <p className="assumed">Assumed: {m.assumed.join(" · ")}</p>}
                    <Markdown text={m.text} lead={m.chart ? <Chart chart={m.chart} /> : null} />
                    {m.who === "bot" && !m.error && (
                      <footer>
                        <span className="note">{m.refused ? "Not available" : m.narrated ? "Summary by a language model; every figure is checked against the data" : "Figures only"}{m.viaModel ? " · question interpreted by a language model" : ""}</span>
                        <button type="button" className="link" onClick={() => copy(m)}>{copied === m.id ? <><Check />Copied</> : <><Copy />Copy</>}</button>
                      </footer>
                    )}
                    {m.retry && <button type="button" className="chip" onClick={() => ask(m.retry!)}><Retry />Try again</button>}
                  </div>
                </article>
              ))}
              {busy && <div className="msg bot"><span className="avatar" aria-hidden><Float size={22} /></span><div className="bubble typing" role="status" aria-label="Looking at the data"><span /><span /><span /></div></div>}
              {last?.who === "bot" && last.suggestions && !busy && (
                <div className="chips" aria-label="Suggested follow-up questions">{last.suggestions.map((s) => <button key={s} type="button" className="chip" onClick={() => ask(s)}>{s}</button>)}</div>
              )}
              <div ref={end} />
            </div>
          </div>
        </div>

        <form className="composer" onSubmit={submit}>
          <div className="box">
            <textarea ref={input} rows={1} value={text} maxLength={MAX} autoFocus autoComplete="off" aria-label="Your question"
              placeholder="Ask about the ocean data…" onChange={(e) => setText(e.target.value)} onKeyDown={onKey} />
            {text.length >= 240 && <span className={`count${text.length >= MAX ? " full" : ""}`}>{text.length}/{MAX}</span>}
            <button className="send" disabled={busyId !== null || !text.trim()} aria-label={busy ? "Answering" : "Send question"}>{busy ? <i className="spin" /> : <Send />}</button>
          </div>
          <p className="hint"><kbd>Enter</kbd> send · <kbd>Shift</kbd>+<kbd>Enter</kbd> new line · <kbd>/</kbd> focus · <kbd>↑</kbd> last question</p>
        </form>
      </div>
    </div>
  );
}
