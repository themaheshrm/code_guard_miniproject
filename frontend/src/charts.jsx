import { createContext, useContext } from "react";
import { pct } from "./lib.js";

// Chart palette matching tokens.css: ink shades for data series, pen red for flags, green for clear, amber for
// "Attention". Series are also told apart by legend labels, never by colour alone.
const PALETTE = {
  dark: { ai: "#ede6d6", sim: "#a69e8f", sec: "#ee7468", s1: "#cfc7b6", s2: "#8f877a", s3: "#8f877a",
    good: "#86be8c", warn: "#e3a548", bad: "#ee7468", crit: "#ff9d92", grid: "rgba(237,230,214,.08)", axis: "#a69e8f", surface: "#211f1b",
    onStrong: "#1b1a17", heatLo: [36, 34, 30], heatHi: [238, 116, 104] },
  light: { ai: "#1c1a17", sim: "#6b6458", sec: "#b3261e", s1: "#4a453d", s2: "#8f8576", s3: "#8f8576",
    good: "#2e6b39", warn: "#8a5300", bad: "#b3261e", crit: "#7f1a14", grid: "rgba(28,26,23,.08)", axis: "#6b6458", surface: "#fbf8f2",
    onStrong: "#fbf8f2", heatLo: [238, 230, 214], heatHi: [179, 38, 30] },
};

export const ThemeCtx = createContext("dark");
export const useColors = () => PALETTE[useContext(ThemeCtx)] || PALETTE.dark;

export const axisProps = (c) => ({ stroke: c.axis, tick: { fill: c.axis, fontSize: 11 }, tickLine: false, axisLine: false });

export function ChartTip({ active, payload, label, fmt = (v) => v, labelFmt = (l) => l }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="ctip">
      {label != null && <div className="ctip-l">{labelFmt(label)}</div>}
      {payload.map((p) => (
        <div key={p.dataKey ?? p.name} className="ctip-r">
          <span className="sw" style={{ background: p.color || p.payload?.fill }} />
          <span className="grow">{p.name}</span><b>{fmt(p.value, p)}</b>
        </div>
      ))}
    </div>
  );
}

function heatColor(v, c) {
  const t = Math.max(0, Math.min(1, v)) ** 0.8;
  const mix = c.heatLo.map((lo, i) => Math.round(lo + (c.heatHi[i] - lo) * t));
  return `rgb(${mix.join(",")})`;
}

/** Pairwise similarity matrix; sequential single hue, value printed in each cell, click selects the pair. */
export function Heatmap({ names, matrix, languages, onSelect, selected, threshold = 0.5 }) {
  const c = useColors();
  const n = names.length;
  return (
    <div className="heat-wrap">
      <div className="heat" style={{ gridTemplateColumns: `minmax(90px, 160px) repeat(${n}, minmax(34px, 1fr))` }} role="grid" aria-label="Pairwise similarity heatmap">
        <span />
        {names.map((nm, j) => <span key={j} className="heat-col" title={nm}>{j + 1}</span>)}
        {names.map((a, i) => [
          <span key={`l${i}`} className="heat-row" title={a}><em>{i + 1}</em>{a}</span>,
          ...names.map((b, j) => {
            const v = matrix[i][j];
            const cross = languages && languages[i] !== languages[j];
            const active = selected && ((selected[0] === a && selected[1] === b) || (selected[0] === b && selected[1] === a));
            const strong = v >= 0.55;
            return (
              <button key={`${i}-${j}`} className={`cell${active ? " on" : ""}${v >= threshold && i !== j ? " flag" : ""}`} disabled={i === j || cross}
                title={i === j ? a : cross ? "Different languages — not compared" : `${a} ↔ ${b}: ${pct(v)}`}
                style={{ background: i === j || cross ? undefined : heatColor(v, c), color: strong ? c.onStrong : undefined }}
                onClick={() => onSelect?.(i < j ? [a, b] : [b, a])}>
                {i === j ? "" : cross ? "·" : Math.round(v * 100)}
              </button>
            );
          }),
        ])}
      </div>
      <div className="heat-legend" aria-hidden><span>0%</span><i style={{ background: `linear-gradient(90deg, ${heatColor(0, c)}, ${heatColor(1, c)})` }} /><span>100%</span>
        <span className="muted">· outlined cells ≥ threshold {pct(threshold)}</span></div>
    </div>
  );
}

export function ConfusionMatrix({ cm, labels = ["human", "AI"] }) {
  const total = Math.max(1, cm.tn + cm.fp + cm.fn + cm.tp);
  const cell = (v, good) => <div className={`cm-c ${good ? "good" : "bad"}`} style={{ "--a": 0.12 + Math.min(0.6, (v / total) * 1.6) }}><b>{v}</b><small>{pct(v / total)}</small></div>;
  return (
    <div className="cm" aria-label="Confusion matrix">
      <div /><div className="cm-h">pred. {labels[0]}</div><div className="cm-h">pred. {labels[1]}</div>
      <div className="cm-h">actual {labels[0]}</div>{cell(cm.tn, true)}{cell(cm.fp, false)}
      <div className="cm-h">actual {labels[1]}</div>{cell(cm.fn, false)}{cell(cm.tp, true)}
    </div>
  );
}

export function LegendRow({ items }) {
  return <div className="legend">{items.map(([label, color, value]) => (
    <span key={label}><i style={{ background: color }} />{label}{value != null && <b>{value}</b>}</span>))}</div>;
}
