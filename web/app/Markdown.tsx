import React from "react";

// Just what the answers use: paragraphs, **bold** and pipe tables. No raw HTML is ever rendered.
const inline = (s: string) => s.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : p));

export function Markdown({ text }: { text: string }) {
  const blocks: React.ReactNode[] = [];
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; ) {
    if (lines[i].startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        if (!/^\|[\s|-]+\|$/.test(lines[i])) rows.push(lines[i].split("|").slice(1, -1).map((c) => c.trim()));
        i++;
      }
      blocks.push(
        <div className="table" key={i}>
          <table>
            <thead><tr>{rows[0].map((c, j) => <th key={j}>{c}</th>)}</tr></thead>
            <tbody>{rows.slice(1).map((r, k) => <tr key={k}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
    } else {
      if (lines[i].trim()) blocks.push(<p key={i}>{inline(lines[i])}</p>);
      i++;
    }
  }
  return <>{blocks}</>;
}
