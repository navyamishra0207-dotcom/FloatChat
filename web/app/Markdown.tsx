import React from "react";

// Just what the answers use: paragraphs, lists, **bold**, *italic* and pipe tables. No raw HTML is rendered.
const inline = (s: string) =>
  s.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g).map((p, i) =>
    p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : p.startsWith("*") && p.length > 2 ? <em key={i}>{p.slice(1, -1)}</em> : p);

function csv(rows: string[][]) {
  const cell = (c: string) => `"${c.replace(/\*\*/g, "").replace(/"/g, '""')}"`;
  return rows.map((r) => r.map(cell).join(",")).join("\r\n");
}
function download(rows: string[][]) {
  const url = URL.createObjectURL(new Blob(["\ufeff" + csv(rows)], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = "floatchat-table.csv"; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Markdown({ text, lead }: { text: string; lead?: React.ReactNode }) {
  const blocks: React.ReactNode[] = [];
  let placed = !lead; // `lead` (a chart) goes just before the first table, or at the end
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; ) {
    if (lines[i].startsWith("|")) {
      if (!placed) { blocks.push(<React.Fragment key="lead">{lead}</React.Fragment>); placed = true; }
      const rows: string[][] = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        if (!/^\|[\s|-]+\|$/.test(lines[i])) rows.push(lines[i].split("|").slice(1, -1).map((c) => c.trim()));
        i++;
      }
      blocks.push(
        <div className="table-wrap" key={`t${i}`}>
          <div className="table-tools"><button type="button" className="link" onClick={() => download(rows)} aria-label="Download this table as CSV">Download CSV</button></div>
          <div className="table">
            <table>
              <thead><tr>{rows[0].map((c, j) => <th key={j}>{c}</th>)}</tr></thead>
              <tbody>{rows.slice(1).map((r, k) => <tr key={k}>{r.map((c, j) => <td key={j}>{inline(c)}</td>)}</tr>)}</tbody>
            </table>
          </div>
        </div>,
      );
    } else if (/^- /.test(lines[i])) {
      const items: string[] = [];
      while (i < lines.length && /^- /.test(lines[i])) items.push(lines[i++].slice(2));
      blocks.push(<ul key={`u${i}`}>{items.map((t, k) => <li key={k}>{inline(t)}</li>)}</ul>);
    } else {
      if (lines[i].trim()) blocks.push(<p key={`p${i}`}>{inline(lines[i])}</p>);
      i++;
    }
  }
  if (!placed) blocks.push(<React.Fragment key="lead">{lead}</React.Fragment>);
  return <>{blocks}</>;
}
