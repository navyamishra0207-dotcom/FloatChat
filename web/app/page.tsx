"use client";
import { FormEvent, useRef, useState } from "react";
import { Markdown } from "./Markdown";

type Msg = { who: "you" | "bot"; text: string; note?: string };
const EXAMPLES = [
  "Find suspicious readings in the Arabian Sea in 2022",
  "Average temperature at 100 dbar in the Bay of Bengal in 2022",
  "What data is loaded?",
];

export default function Page() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  async function ask(question: string) {
    if (!question.trim() || busy) return;
    setMessages((m) => [...m, { who: "you", text: question }]);
    setBusy(true);
    try {
      const res = await fetch("/api/chat", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question }) });
      const body = await res.json();
      setMessages((m) => [...m, res.ok
        ? { who: "bot", text: body.text, note: body.narrated ? "Explained by a language model; figures below are from the data." : "Figures only (no language-model explanation)." }
        : { who: "bot", text: body.error ?? "Something went wrong." }]);
    } catch {
      setMessages((m) => [...m, { who: "bot", text: "Could not reach the server. Try again." }]);
    } finally {
      setBusy(false);
    }
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    const q = input.current?.value ?? "";
    if (input.current) input.current.value = "";
    void ask(q);
  }

  return (
    <main>
      <h1>FloatChat</h1>
      <p className="lead">Ask about Argo float readings in the Arabian Sea and Bay of Bengal: suspicious readings, average temperature or salinity at a depth, and what data is loaded. Anomalies are unverified flags.</p>
      {messages.length === 0 && (
        <ul className="examples">{EXAMPLES.map((q) => <li key={q}><button type="button" onClick={() => ask(q)}>{q}</button></li>)}</ul>
      )}
      <div className="log" aria-live="polite">
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.who}`}>
            <Markdown text={m.text} />
            {m.note && <small>{m.note}</small>}
          </div>
        ))}
        {busy && <div className="msg bot">Looking…</div>}
      </div>
      <form onSubmit={submit}>
        <input ref={input} maxLength={300} placeholder="Ask a question" aria-label="Question" autoFocus />
        <button disabled={busy}>Ask</button>
      </form>
    </main>
  );
}
