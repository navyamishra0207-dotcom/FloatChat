"use client";
import { useEffect, useRef, useState } from "react";
import { Float } from "./Float";
import { Close, Moon, Pencil, Plus, Search, Sun, Trash } from "./Icons";
import { groupByDay, searchConvos, type Convo } from "@/lib/history";

type Props = {
  convos: Convo[]; activeId: string; open: boolean; dark: boolean; busyId: string | null;
  onNew: () => void; onSelect: (id: string) => void; onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void; onClearAll: () => void; onTheme: () => void; onClose: () => void;
};

export function Sidebar({ convos, activeId, open, dark, busyId, onNew, onSelect, onRename, onDelete, onClearAll, onTheme, onClose }: Props) {
  const [query, setQuery] = useState("");
  const [renaming, setRenaming] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [confirm, setConfirm] = useState<string | "all" | null>(null);
  const rename = useRef<HTMLInputElement>(null);
  useEffect(() => { if (renaming) rename.current?.select(); }, [renaming]);

  const shown = searchConvos(convos, query);
  const groups = groupByDay(shown);
  const finishRename = (save: boolean) => {
    if (renaming && save && draft.trim()) onRename(renaming, draft.trim().slice(0, 60));
    setRenaming(null);
  };

  return (
    <>
      <div className={`scrim${open ? " on" : ""}`} onClick={onClose} aria-hidden />
      <aside className={`side${open ? " open" : ""}`} aria-label="Chat history">
        <div className="side-top">
          <div className="brand"><Float size={26} /><span>FloatChat</span></div>
          <button type="button" className="icon-btn only-small" onClick={onClose} aria-label="Close menu"><Close /></button>
        </div>
        <button type="button" className="new-chat" onClick={onNew}><Plus />New chat</button>
        {convos.length > 1 && (
          <label className="search"><Search /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search chats" aria-label="Search chats" /></label>
        )}

        <nav className="history" aria-label="Past chats">
          {convos.length === 0 && <p className="empty-note">Your conversations are saved here, on this device.</p>}
          {convos.length > 0 && shown.length === 0 && <p className="empty-note">No chats match “{query}”.</p>}
          {groups.map((g) => (
            <section key={g.label}>
              <h2>{g.label}</h2>
              <ul>
                {g.items.map((c) => (
                  <li key={c.id} className={c.id === activeId ? "current" : ""}>
                    {renaming === c.id ? (
                      <input ref={rename} className="rename" value={draft} maxLength={60} aria-label="Chat name" onChange={(e) => setDraft(e.target.value)} onBlur={() => finishRename(true)}
                        onKeyDown={(e) => { if (e.key === "Enter") finishRename(true); if (e.key === "Escape") finishRename(false); }} />
                    ) : confirm === c.id ? (
                      <div className="confirm" role="alertdialog" aria-label={`Delete ${c.title}?`}>
                        <span>Delete this chat?</span>
                        <button type="button" className="danger" onClick={() => { onDelete(c.id); setConfirm(null); }}>Delete</button>
                        <button type="button" onClick={() => setConfirm(null)}>Cancel</button>
                      </div>
                    ) : (
                      <>
                        <button type="button" className="row" onClick={() => onSelect(c.id)} aria-current={c.id === activeId ? "page" : undefined} title={c.title}>
                          <span className="row-title">{c.title}</span>{busyId === c.id && <i className="pulse" aria-label="Answering" />}
                        </button>
                        <span className="row-actions">
                          <button type="button" className="icon-btn" aria-label={`Rename ${c.title}`} onClick={() => { setDraft(c.title); setRenaming(c.id); }}><Pencil /></button>
                          <button type="button" className="icon-btn" aria-label={`Delete ${c.title}`} onClick={() => setConfirm(c.id)}><Trash /></button>
                        </span>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </nav>

        <div className="side-foot">
          {confirm === "all" ? (
            <div className="confirm" role="alertdialog" aria-label="Clear all chats?">
              <span>Clear all chats?</span>
              <button type="button" className="danger" onClick={() => { onClearAll(); setConfirm(null); }}>Clear</button>
              <button type="button" onClick={() => setConfirm(null)}>Cancel</button>
            </div>
          ) : (
            <>
              <button type="button" className="foot-btn" onClick={onTheme}>{dark ? <Sun /> : <Moon />}{dark ? "Light mode" : "Dark mode"}</button>
              {convos.length > 0 && <button type="button" className="foot-btn" onClick={() => setConfirm("all")}><Trash />Clear all chats</button>}
            </>
          )}
        </div>
      </aside>
    </>
  );
}
