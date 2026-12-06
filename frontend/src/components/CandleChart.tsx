import { useEffect, useId, useLayoutEffect, useRef, useState, type PointerEvent, type ReactNode } from "react";
import type { CaseChart } from "../types";

// 이동평균선 색 (설명 카드와 같이 쓴다): 5일 주황, 20일 보라, 그 밖(60일 등) 초록
export const LINE_COLORS: Record<string, string> = { "5일선": "#ff9500", "20일선": "#8b5cf6" };
export const lineColor = (label: string) => LINE_COLORS[label] ?? "#00a86b";
// 하이라이트는 노란색 하나로: 구간(span)은 옅게, 조건이 생긴 날(trigger)은 진하게
export const HILITE = "#ffd54a";
export const SPAN_OPACITY = 0.22;
export const TRIG_OPACITY = 0.6;
export const HLINE_COLOR = "#191f28";
export const hlineColor = (muted?: boolean) => (muted ? "#adb5bd" : HLINE_COLOR);

const STEP = 7;          // 봉 하나 너비(px): 차트가 화면보다 길면 옆으로 스크롤
const AXIS_W = 54;       // 오른쪽 가격 축 너비
const padT = 14, padB = 36, padR = 6;

const won = (v: number) => Math.round(v).toLocaleString("ko-KR");

// 가격 축 눈금: 1·2·2.5·5 × 10^k 단위로 4~5개
function ticks(lo: number, hi: number, want = 4): number[] {
  const raw = (hi - lo) / want || 1;
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw) ?? 10 * p;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
  return out;
}

// 경향의 '가장 최근 사례' 봉(캔들) 차트: 빨강 = 양봉, 파랑 = 음봉
//   처음엔 매매일이 오른쪽 끝에 오도록 스크롤해 두고, 옆으로 밀면 이전·이후 흐름을 볼 수 있다.
//   오른쪽에 가격 축, 가로 기준선 위에 그 가격, 누르면(드래그가 아닌 탭) onTap → 설명 카드(overlay)
export default function CandleChart({ data, side, height = 210, onTap, overlay }: {
  data: CaseChart;
  side: "buy" | "sell";
  height?: number;
  onTap?: () => void;
  overlay?: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  const clipId = "cc" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const scroller = useRef<HTMLDivElement>(null);
  const [view, setView] = useState(280);
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setView(Math.max(120, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const n = data.c.length;
  const lines = data.lines ?? [];
  const hlines = data.hlines ?? [];
  const marks = data.marks ?? [{ i: data.trade, side, label: side === "buy" ? "매수" : "매도" }];
  const step = Math.max(STEP, (view - padR) / Math.max(1, n));
  const W = Math.max(view, Math.round(step * n + padR));
  const bw = Math.max(1.5, Math.min(9, step * 0.62));
  const X = (i: number) => step * (i + 0.5);

  // 가격 축은 지금 화면에 보이는 봉 기준 (스크롤하면 따라 바뀜)
  const startLeft = Math.max(0, X(data.trade) + step * 2 - view);
  const [left, setLeft] = useState<number | null>(null);
  const curLeft = left ?? startLeft;
  const i0 = Math.max(0, Math.floor(curLeft / step) - 1);
  const i1 = Math.min(n - 1, Math.ceil((curLeft + view) / step));
  const seen = <T,>(xs: T[]) => xs.slice(i0, i1 + 1);
  const vals = [...seen(data.l), ...seen(data.h), ...hlines.filter((x) => x.from <= i1).map((x) => x.value),
                ...lines.flatMap((x) => seen(x.values).filter((v): v is number => v != null))];
  const lo0 = Math.min(...vals), hi0 = Math.max(...vals);
  const pad = (hi0 - lo0 || hi0 || 1) * 0.04;
  const lo = lo0 - pad, hi = hi0 + pad, rng = hi - lo;
  const plotB = height - padB;
  const Y = (v: number) => padT + ((hi - v) / rng) * (plotB - padT);
  const top = padT - 4, bandH = plotB - padT + 8;
  const path = (vs: (number | null)[]) =>
    vs.reduce((d, v, i) => (v == null ? d : d + `${d && vs[i - 1] != null ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`), "");
  const yt = ticks(lo, hi);

  // 매매일이 오른쪽 끝(화살표가 잘리지 않게 봉 2개 여유)에 오도록
  useLayoutEffect(() => {
    const el = scroller.current;
    if (el) el.scrollLeft = startLeft;
    setLeft(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, view]);
  const frame = useRef(0);
  const onScroll = () => {
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => scroller.current && setLeft(scroller.current.scrollLeft));
  };

  // 마우스로 끌어서 스크롤 (터치는 브라우저 기본 스크롤). 조금이라도 끌었으면 탭으로 치지 않는다.
  const drag = useRef<{ x: number; left: number; moved: boolean } | null>(null);
  const onDown = (e: PointerEvent) => {
    if (e.pointerType !== "mouse" || !scroller.current) return;
    drag.current = { x: e.clientX, left: scroller.current.scrollLeft, moved: false };
  };
  const onMove = (e: PointerEvent) => {
    const d = drag.current;
    if (!d || !scroller.current) return;
    const dx = e.clientX - d.x;
    if (Math.abs(dx) > 4) d.moved = true;
    if (d.moved) scroller.current.scrollLeft = d.left - dx;
  };
  const onUp = () => {
    setTimeout(() => (drag.current = null), 0);
  };
  const onClick = () => {
    if (drag.current?.moved) return;
    onTap?.();
  };

  // 날짜 눈금: 달이 바뀌는 첫 거래일 (1월은 연도까지)
  const months: { i: number; label: string }[] = [];
  data.dates.forEach((d, i) => {
    if (i === 0 || d.slice(0, 7) === data.dates[i - 1].slice(0, 7)) return;
    const [y, m] = d.split("-");
    const label = m === "01" ? `${y}.01` : `${Number(m)}월`;
    if (!months.length || X(i) - X(months[months.length - 1].i) > 34) months.push({ i, label });
  });

  // 가로 기준선의 가격 글씨: 매매일이 화면에 있으면 그 바로 왼쪽, 아니면 보이는 화면의 오른쪽 끝
  const edge = curLeft + view - 6;
  const tx = X(data.trade);
  const labelX = Math.max(60, tx > curLeft && tx < edge ? tx - step * 1.5 : edge);

  return (
    <div ref={box} className="candle-chart" style={{ height }} onClick={onClick}>
      <div ref={scroller} className="cc-scroll" style={{ right: AXIS_W }} onScroll={onScroll} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp}
           onPointerLeave={onUp}>
        <svg width={W} height={height} viewBox={`0 0 ${W} ${height}`}>
          <defs>
            <clipPath id={clipId}><rect x={0} y={top} width={W} height={bandH} /></clipPath>
          </defs>
          {yt.map((v) => (
            <line key={v} x1={0} x2={W} y1={Y(v)} y2={Y(v)} stroke="#f2f4f6" strokeWidth="1" />
          ))}
          {data.span && (
            <rect x={X(data.span.from) - step / 2} y={top} width={step * (data.span.to - data.span.from + 1)} height={bandH}
                  fill={HILITE} opacity={SPAN_OPACITY} rx="3" />
          )}
          {data.trigger >= 0 && (
            <rect x={X(data.trigger) - step / 2} y={top} width={step} height={bandH} fill={HILITE} opacity={TRIG_OPACITY} rx="2" />
          )}
          <g clipPath={`url(#${clipId})`}>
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
          </g>
          {hlines.map((x) => (
            <g key={x.label}>
              <line x1={X(x.from) - step / 2} x2={W} y1={Y(x.value)} y2={Y(x.value)}
                    stroke={hlineColor(x.muted)} strokeWidth="1.2" strokeDasharray="4 3" opacity=".75" clipPath={`url(#${clipId})`} />
              <text x={labelX} y={Y(x.value) - 5} textAnchor="end" className="cc-hlabel"
                    style={{ fill: hlineColor(x.muted) }}>
                {x.label}
              </text>
            </g>
          ))}
          {marks.map((m, k) => {
            const col = m.side === "buy" ? "#f04452" : "#3182f6";
            return (
              <g key={k}>
                <path d={`M${X(m.i)} ${plotB + 4} l-5 8 h10 z`} fill={col} />
                <text x={X(m.i)} y={plotB + 22} textAnchor="middle" className="axis" style={{ fill: col, fontWeight: 600 }}>
                  {m.side === "buy" ? "매수" : "매도"}
                </text>
              </g>
            );
          })}
          {months.map((m) => (
            <g key={m.i}>
              <line x1={X(m.i) - step / 2} x2={X(m.i) - step / 2} y1={plotB} y2={plotB + 3} stroke="#d1d6db" />
              <text x={X(m.i) - step / 2 + 2} y={height - 2} className="axis">{m.label}</text>
            </g>
          ))}
        </svg>
      </div>
      <svg className="cc-yaxis" width={AXIS_W} height={height} aria-hidden>
        {yt.map((v) => (
          <text key={v} x={6} y={Y(v) + 3.5} className="axis">{won(v)}</text>
        ))}
      </svg>
      {overlay}
    </div>
  );
}
