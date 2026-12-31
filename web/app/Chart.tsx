"use client";
import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { Chart as ChartData } from "@/lib/types";

const W = 640, H = 310, M = { l: 54, r: 18, t: 30, b: 52 };
const PW = W - M.l - M.r, PH = H - M.t - M.b;

function niceTicks(min: number, max: number, count = 5): number[] {
  if (min === max) { min -= 1; max += 1; }
  const step0 = (max - min) / count, mag = 10 ** Math.floor(Math.log10(step0)), norm = step0 / mag;
  const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
  const out: number[] = [];
  for (let v = Math.floor(min / step) * step; v <= Math.ceil(max / step) * step + step / 2; v += step) out.push(Number(v.toFixed(10)));
  return out;
}
const fmt = (v: number) => (Math.abs(v) >= 1000 ? v.toLocaleString("en-US") : String(Number(v.toFixed(3))));

export function Chart({ chart }: { chart: ChartData }) {
  const [active, setActive] = useState<number | null>(null);
  const ref = useRef<SVGSVGElement>(null);
  const profile = chart.type === "profile";
  const all = chart.series.flatMap((s) => s.values).filter((v): v is number => v !== null);
  if (!all.length) return null;
  const ticks = niceTicks(Math.min(...all), Math.max(...all));
  const lo = ticks[0], hi = ticks.at(-1)!;
  const n = chart.x.length;
  // position of category i along its axis, and of a value along the value axis
  const cat = (i: number) => (profile ? M.t + (n === 1 ? PH / 2 : (i * PH) / (n - 1)) : M.l + (n === 1 ? PW / 2 : (i * PW) / (n - 1)));
  const val = (v: number) => (profile ? M.l + ((v - lo) / (hi - lo)) * PW : M.t + (1 - (v - lo) / (hi - lo)) * PH);
  const point = (i: number, v: number): [number, number] => (profile ? [val(v), cat(i)] : [cat(i), val(v)]);

  const path = (values: (number | null)[]) => {
    let d = "", pen = false;
    values.forEach((v, i) => { if (v === null) { pen = false; return; } const [x, y] = point(i, v); d += `${pen ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`; pen = true; });
    return d;
  };
  const near = (e: PointerEvent<SVGSVGElement>) => {
    const r = ref.current!.getBoundingClientRect();
    const pos = profile ? ((e.clientY - r.top) / r.height) * H : ((e.clientX - r.left) / r.width) * W;
    let best = 0, bd = Infinity;
    for (let i = 0; i < n; i++) { const dd = Math.abs(cat(i) - pos); if (dd < bd) { bd = dd; best = i; } }
    setActive(best);
  };
  const keys = (e: KeyboardEvent<SVGSVGElement>) => {
    const next = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!next) return;
    e.preventDefault();
    setActive((a) => Math.min(n - 1, Math.max(0, (a ?? (next > 0 ? -1 : n)) + next)));
  };
  const tipPct = active === null ? 0 : profile ? 50 : Math.min(78, Math.max(22, (cat(active) / W) * 100));

  return (
    <figure className="chart">
      <figcaption>{chart.title}</figcaption>
      {chart.series.length > 1 && (
        <ul className="legend">{chart.series.map((s, k) => <li key={s.name}><i style={{ background: `var(--series-${k + 1})` }} />{s.name}</li>)}</ul>
      )}
      <div className="plot">
        <svg ref={ref} viewBox={`0 0 ${W} ${H}`} role="img" tabIndex={0}
          aria-label={`${chart.title}. Use the arrow keys to read each value; the table below has all figures.`}
          onPointerMove={near} onPointerLeave={() => setActive(null)} onKeyDown={keys}
          onFocus={() => setActive((a) => a ?? 0)} onBlur={() => setActive(null)}>
          {ticks.map((t) => profile
            ? <g key={t}><line className="grid" x1={val(t)} x2={val(t)} y1={M.t} y2={M.t + PH} /><text className="tick" x={val(t)} y={M.t + PH + 16} textAnchor="middle">{fmt(t)}</text></g>
            : <g key={t}><line className="grid" x1={M.l} x2={M.l + PW} y1={val(t)} y2={val(t)} /><text className="tick" x={M.l - 8} y={val(t) + 4} textAnchor="end">{fmt(t)}</text></g>)}
          {chart.x.map((label, i) => (n <= 12 || i % Math.ceil(n / 12) === 0) && (profile
            ? <text key={i} className="tick" x={M.l - 8} y={cat(i) + 4} textAnchor="end">{label}</text>
            : <text key={i} className="tick" x={cat(i)} y={M.t + PH + 18} textAnchor="middle">{label}</text>))}
          <text className="axis-title" x={profile ? M.l + PW / 2 : 4} y={profile ? H - 6 : 12} textAnchor={profile ? "middle" : "start"}>{chart.yLabel}</text>
          {active !== null && (profile
            ? <line className="cross" x1={M.l} x2={M.l + PW} y1={cat(active)} y2={cat(active)} />
            : <line className="cross" x1={cat(active)} x2={cat(active)} y1={M.t} y2={M.t + PH} />)}
          {chart.series.map((s, k) => (
            <g key={s.name} style={{ color: `var(--series-${k + 1})` }}>
              <path d={path(s.values)} className="line" />
              {s.values.map((v, i) => v === null ? null : <circle key={i} className={`dot${active === i ? " on" : ""}`} cx={point(i, v)[0]} cy={point(i, v)[1]} r={active === i ? 5.5 : 4} />)}
            </g>
          ))}
        </svg>
        {active !== null && (
          <div className="tip" style={{ left: `${tipPct}%` }} role="status">
            <b>{profile ? `${chart.x[active]} dbar` : chart.x[active]}</b>
            {chart.series.map((s, k) => (
              <div key={s.name}><i style={{ background: `var(--series-${k + 1})` }} /><strong>{s.values[active] === null ? "—" : fmt(s.values[active]!)}</strong><span>{s.name}</span></div>
            ))}
          </div>
        )}
      </div>
    </figure>
  );
}
