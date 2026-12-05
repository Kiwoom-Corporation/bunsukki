import { useEffect, useRef, useState } from "react";
import type { CaseChart } from "../types";

// 이동평균선 색 (범례와 같이 쓴다): 5일 주황, 20일 보라, 그 밖(60일 등) 초록
export const LINE_COLORS: Record<string, string> = { "5일선": "#ff9500", "20일선": "#8b5cf6" };
export const lineColor = (label: string) => LINE_COLORS[label] ?? "#00a86b";
export const SPAN_FILL = "#3182f6";
export const HLINE_COLOR = "#191f28";
export const hlineColor = (muted?: boolean) => (muted ? "#adb5bd" : HLINE_COLOR);

// 경향의 '가장 최근 사례' 봉(캔들) 차트: 빨강 = 양봉, 파랑 = 음봉
//   span(조건을 본 구간) 옅은 파란 띠 · trigger(조건이 생긴 날) 노란 띠 · 이동평균선 · 가로 기준선(점선) · 매매일 화살표
export default function CandleChart({ data, side, height = 180 }: { data: CaseChart; side: "buy" | "sell"; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(320);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(120, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const n = data.c.length;
  const lines = data.lines ?? [];
  const hlines = data.hlines ?? [];
  const marks = data.marks ?? [{ i: data.trade, side, label: side === "buy" ? "매수" : "매도" }];
  const padT = 8, padB = 22, padR = 4, padL = 4;
  const vals = [...data.l, ...data.h, ...hlines.map((x) => x.value),
                ...lines.flatMap((x) => x.values.filter((v): v is number => v != null))];
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const rng = hi - lo || 1;
  const step = (W - padL - padR) / n;
  const bw = Math.max(1.5, Math.min(9, step * 0.62));
  const X = (i: number) => padL + step * (i + 0.5);
  const Y = (v: number) => padT + ((hi - v) / rng) * (height - padT - padB);
  const top = padT - 4, bandH = height - padT - padB + 8;
  const path = (vs: (number | null)[]) =>
    vs.reduce((d, v, i) => (v == null ? d : d + `${d && vs[i - 1] != null ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`), "");

  return (
    <div ref={ref} className="candle-chart">
      <svg width={W} height={height} viewBox={`0 0 ${W} ${height}`}>
        {data.span && (
          <rect x={X(data.span.from) - step / 2} y={top} width={step * (data.span.to - data.span.from + 1)} height={bandH}
                fill={SPAN_FILL} opacity=".08" rx="3" />
        )}
        {data.trigger >= 0 && (
          <rect x={X(data.trigger) - step / 2} y={top} width={step} height={bandH} fill="#ffd54a" opacity=".4" rx="3" />
        )}
        {data.c.map((c, i) => {
          const o = data.o[i];
          const col = c >= o ? "#f04452" : "#3182f6";
          const y = Y(Math.max(o, c));
          const h = Math.max(1, Math.abs(Y(o) - Y(c)));
          return (
            <g key={i}>
              <line x1={X(i)} x2={X(i)} y1={Y(data.h[i])} y2={Y(data.l[i])} stroke={col} strokeWidth="1" />
              <rect x={X(i) - bw / 2} y={y} width={bw} height={h} fill={col} />
            </g>
          );
        })}
        {lines.map((x) => (
          <path key={x.label} d={path(x.values)} fill="none" stroke={lineColor(x.label)} strokeWidth="1.6" strokeLinejoin="round" />
        ))}
        {hlines.map((x) => (
          <line key={x.label} x1={X(x.from) - step / 2} x2={W - padR} y1={Y(x.value)} y2={Y(x.value)}
                stroke={hlineColor(x.muted)} strokeWidth="1.2" strokeDasharray="4 3" opacity=".75" />
        ))}
        {marks.map((m, k) => {
          const col = m.side === "buy" ? "#f04452" : "#3182f6";
          return (
            <g key={k}>
              <path d={`M${X(m.i)} ${height - padB + 4} l-5 8 h10 z`} fill={col} />
              <text x={X(m.i)} y={height - 2} textAnchor="middle" className="axis" style={{ fill: col }}>
                {m.side === "buy" ? "매수" : "매도"}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
