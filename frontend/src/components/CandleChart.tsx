import { useEffect, useId, useLayoutEffect, useRef, useState, type MouseEvent, type PointerEvent, type ReactNode } from "react";
import type { CaseChart } from "../types";

// 이동평균선 색 (설명 카드와 같이 쓴다): 5일 주황, 20일 보라, 그 밖(60일 등) 초록
export const LINE_COLORS: Record<string, string> = { "5일선": "#ff9500", "20일선": "#8b5cf6" };
export const lineColor = (label: string) => LINE_COLORS[label] ?? "#00a86b";
// 하이라이트는 분홍색 하나로: 구간(span)은 옅게, 조건이 생긴 날(trigger)은 진하게
export const HILITE = "#c18ea1";
export const SPAN_OPACITY = 0.22;
export const TRIG_OPACITY = 0.6;
export const HLINE_COLOR = "#261e31";
export const hlineColor = (muted?: boolean) => (muted ? "#8f8a86" : HLINE_COLOR);

// 차트를 누른 자리: 진한 분홍 띠(trigger) · 옅은 분홍 띠(span) · 그 밖(chart)
export type Region = "trigger" | "span" | "chart";

const VISIBLE = 40;      // 한 화면에 보이는 봉 수 (나머지는 옆으로 스크롤)
const WEEKS_BEFORE = 12; // 차트 전체 기간: 매매일 전 12주 ~ 매매일 뒤 1주 (13주)
const WEEKS_AFTER = 1;
const AXIS_W = 54;       // 오른쪽 가격 축 너비
const END_PAD = 14;      // 마지막 봉 오른쪽 여백 (매수·매도 글씨가 잘리지 않게)
const LONG_PRESS = 380;  // 꾹 누르기 (ms)
const padT = 14, padB = 36;

const won = (v: number) => Math.round(v).toLocaleString("ko-KR");
const WEEK = "일월화수목금토";

// 가격 축 눈금: 1·2·2.5·5 × 10^k 단위로 4~5개
function ticks(lo: number, hi: number, want = 4): number[] {
  const raw = (hi - lo) / want || 1;
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw) ?? 10 * p;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
  return out;
}

// 사례 차트를 '매매일 전 12주 ~ 매매일 뒤 1주'(13주)로 자른다. 그 밖의 봉은 보여 주지 않는다.
//   버틴 기간(span)이 12주보다 길어도 앞을 더 남기지 않고, 띠가 차트 왼쪽 끝부터 시작한다.
//   매매일 뒤 봉이 없는 결과(예전 분석, 최근 매매)는 있는 데까지만.
export function trimCase(c: CaseChart, before = WEEKS_BEFORE, after = WEEKS_AFTER): CaseChart {
  const t = Math.min(c.trade, c.c.length - 1);
  const [y, m, d] = c.dates[t].split("-").map(Number);
  const day = (n: number) => new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
  const from = day(-7 * before), to = day(7 * after);
  const a = Math.max(0, c.dates.findIndex((x) => x >= from));
  let end = t;
  while (end + 1 < c.c.length && c.dates[end + 1] <= to) end++;
  if (a === 0 && end === c.c.length - 1) return c;
  const sl = <T,>(xs: T[]) => xs.slice(a, end + 1);
  const inR = (i: number) => i >= a && i <= end;
  const r = (i: number) => i - a;
  return {
    ...c,
    dates: sl(c.dates), o: sl(c.o), h: sl(c.h), l: sl(c.l), c: sl(c.c),
    trigger: inR(c.trigger) ? r(c.trigger) : -1,
    trade: r(t),
    marks: c.marks?.filter((x) => inR(x.i)).map((x) => ({ ...x, i: r(x.i) })),
    span: c.span && c.span.to >= a && c.span.from <= end
      ? { ...c.span, from: Math.max(0, r(c.span.from)), to: Math.min(r(end), r(c.span.to)) } : null,
    lines: c.lines?.map((x) => ({ ...x, values: sl(x.values) })),
    hlines: c.hlines?.map((x) => ({ ...x, from: Math.max(0, r(x.from)) })),
  };
}

// 경향의 '가장 최근 사례' 봉(캔들) 차트: 빨강 = 양봉, 파랑 = 음봉
//   봉 40개씩 보이고, 처음엔 매매일과 그 뒤 1주가 오른쪽 끝에 오도록 스크롤해 두고, 옆으로 밀면 이전 흐름을 볼 수 있다.
//   탭 → onTap(누른 영역) → 영역별 설명 카드(overlay) / 꾹 누르기 → 그 봉의 날짜·가격
export default function CandleChart({ data, side, height = 210, active, onTap, overlay }: {
  data: CaseChart;
  side: "buy" | "sell";
  height?: number;
  active?: Region | null;
  onTap?: (r: Region) => void;
  overlay?: ReactNode;
}) {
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
  const step = (view - END_PAD) / Math.max(1, Math.min(VISIBLE, n));
  const W = Math.max(view, Math.round(step * n + END_PAD));
  const bw = Math.max(1.5, Math.min(9, step * 0.62));
  const X = (i: number) => step * (i + 0.5);

  // 가격 축은 지금 화면에 보이는 봉 기준 (스크롤하면 따라 바뀜)
  const startLeft = Math.max(0, W - view);      // 처음엔 오른쪽 끝(매매일 뒤 1주까지)이 보이게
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

  // 차트 오른쪽 끝(매매일 + 1주)이 보이도록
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

  // 화면 좌표 → 차트 안 x, 봉 인덱스
  const geo = useRef({ step, n });
  geo.current = { step, n };
  const xAt = (clientX: number) => {
    const el = scroller.current!;
    return clientX - el.getBoundingClientRect().left + el.scrollLeft;
  };
  const idxAt = (clientX: number) =>
    Math.max(0, Math.min(geo.current.n - 1, Math.floor(xAt(clientX) / geo.current.step)));

  // 누른 자리의 영역: 진한 띠는 한 봉이라 좁으니 손가락 너비(±10px)만큼 넉넉히 잡는다
  const regionAt = (x: number): Region => {
    if (data.trigger >= 0 && Math.abs(x - X(data.trigger)) <= Math.max(step / 2, 10)) return "trigger";
    if (data.span && x >= X(data.span.from) - step / 2 && x <= X(data.span.to) + step / 2) return "span";
    return "chart";
  };

  // 꾹 누르기 → 그 봉의 날짜·가격 (누른 채로 옆으로 움직이면 따라감)
  const [press, setPress] = useState<number | null>(null);
  const lp = useRef<{ x: number; y: number; timer: number; on: boolean } | null>(null);
  const mute = useRef(0);          // 꾹 누른 직후 따라오는 click 은 무시
  const startPress = (x: number, y: number) => {
    stopPress();
    lp.current = {
      x, y, on: false,
      timer: window.setTimeout(() => {
        const p = lp.current;
        if (!p) return;
        p.on = true;
        setPress(idxAt(p.x));
        navigator.vibrate?.(8);
      }, LONG_PRESS),
    };
  };
  const stopPress = () => {
    const p = lp.current;
    if (p) {
      clearTimeout(p.timer);
      if (p.on) mute.current = Date.now() + 500;
    }
    lp.current = null;
    setPress(null);
  };

  // 터치: 길게 누르기 전에 움직이면 보통 스크롤, 길게 누른 뒤엔 스크롤 대신 봉을 따라감
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const ts = (e: TouchEvent) => {
      if (e.touches.length !== 1) return stopPress();
      startPress(e.touches[0].clientX, e.touches[0].clientY);
    };
    const tm = (e: TouchEvent) => {
      const p = lp.current;
      if (!p) return;
      const t = e.touches[0];
      if (p.on) {
        e.preventDefault();
        p.x = t.clientX;
        setPress(idxAt(t.clientX));
      } else if (Math.hypot(t.clientX - p.x, t.clientY - p.y) > 8) {
        stopPress();
      }
    };
    el.addEventListener("touchstart", ts, { passive: true });
    el.addEventListener("touchmove", tm, { passive: false });
    el.addEventListener("touchend", stopPress);
    el.addEventListener("touchcancel", stopPress);
    return () => {
      el.removeEventListener("touchstart", ts);
      el.removeEventListener("touchmove", tm);
      el.removeEventListener("touchend", stopPress);
      el.removeEventListener("touchcancel", stopPress);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // 마우스: 끌면 스크롤, 꾹 누르면 날짜·가격. 조금이라도 끌었으면 탭으로 치지 않는다.
  const drag = useRef<{ x: number; left: number; moved: boolean } | null>(null);
  const onDown = (e: PointerEvent) => {
    if (e.pointerType !== "mouse" || !scroller.current) return;
    drag.current = { x: e.clientX, left: scroller.current.scrollLeft, moved: false };
    startPress(e.clientX, e.clientY);
  };
  const onMove = (e: PointerEvent) => {
    if (e.pointerType !== "mouse") return;
    if (lp.current?.on) {
      setPress(idxAt(e.clientX));
      return;
    }
    const d = drag.current;
    if (!d || !scroller.current) return;
    const dx = e.clientX - d.x;
    if (Math.abs(dx) > 4) {
      d.moved = true;
      if (lp.current) stopPress();
    }
    if (d.moved) scroller.current.scrollLeft = d.left - dx;
  };
  const onUp = (e: PointerEvent) => {
    if (e.pointerType !== "mouse") return;
    stopPress();
    setTimeout(() => (drag.current = null), 0);
  };
  const onClick = (e: MouseEvent) => {
    if (drag.current?.moved || Date.now() < mute.current) return;
    onTap?.(regionAt(xAt(e.clientX)));
  };

  // 날짜 눈금: 달이 바뀌는 첫 거래일, 항상 연도.월 (예: 2026.07)
  const months: { i: number; label: string }[] = [];
  data.dates.forEach((d, i) => {
    if (i === 0 || d.slice(0, 7) === data.dates[i - 1].slice(0, 7)) return;
    const [y, m] = d.split("-");
    const label = `${y}.${m}`;                          // 항상 연도까지 (예: 2026.07)
    if (!months.length || X(i) - X(months[months.length - 1].i) > 46) months.push({ i, label });
  });

  // 가로 기준선의 가격 글씨: 매매일이 화면에 있으면 그 바로 왼쪽, 아니면 보이는 화면의 오른쪽 끝
  const edge = curLeft + view - 6;
  const tx = X(data.trade);
  const labelX = Math.max(60, tx > curLeft && tx < edge ? tx - step * 1.5 : edge);

  // 누른 영역 테두리 (카드가 어디를 말하는지 보이게)
  const ring = { fill: "none", stroke: "#302746", strokeWidth: 1.5 };

  return (
    <div className="candle-chart" style={{ height }} onContextMenu={(e) => e.preventDefault()}>
      <div ref={scroller} className="cc-scroll" style={{ right: AXIS_W }} onScroll={onScroll} onClick={onClick}
           onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={onUp}>
        <svg width={W} height={height} viewBox={`0 0 ${W} ${height}`}>
          <defs>
            <clipPath id={clipId}><rect x={0} y={top} width={W} height={bandH} /></clipPath>
          </defs>
          {yt.map((v) => (
            <line key={v} x1={0} x2={W} y1={Y(v)} y2={Y(v)} stroke="#ece8dd" strokeWidth="1" />
          ))}
          {data.span && (
            <rect x={X(data.span.from) - step / 2} y={top} width={step * (data.span.to - data.span.from + 1)} height={bandH}
                  fill={HILITE} opacity={SPAN_OPACITY} rx="3" />
          )}
          {data.trigger >= 0 && (
            <rect x={X(data.trigger) - step / 2} y={top} width={step} height={bandH} fill={HILITE} opacity={TRIG_OPACITY} rx="2" />
          )}
          {active === "span" && data.span && (
            <rect x={X(data.span.from) - step / 2} y={top} width={step * (data.span.to - data.span.from + 1)} height={bandH}
                  rx="3" {...ring} />
          )}
          {active === "trigger" && data.trigger >= 0 && (
            <rect x={X(data.trigger) - step / 2} y={top} width={step} height={bandH} rx="2" {...ring} />
          )}
          <g clipPath={`url(#${clipId})`}>
          {data.c.map((c, i) => {
            const o = data.o[i];
            const col = c >= o ? "#f04452" : "#3182f6";
            const y = Y(Math.max(o, c));
            const h = Math.max(1, Math.abs(Y(o) - Y(c)));
            return (
              <g key={i} opacity={press != null && press !== i ? 0.45 : 1}>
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
          {press != null && (
            <line x1={X(press)} x2={X(press)} y1={top} y2={plotB + 2} stroke="#261e31" strokeWidth="1" strokeDasharray="2 2" opacity=".55" />
          )}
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
              <line x1={X(m.i) - step / 2} x2={X(m.i) - step / 2} y1={plotB} y2={plotB + 3} stroke="#dcd7cd" />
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
      {press == null ? overlay : <PriceTip data={data} i={press} px={X(press) - curLeft} view={view} />}
    </div>
  );
}

// 꾹 누른 봉의 날짜·가격. 봉이 화면 왼쪽 절반이면 오른쪽에, 오른쪽 절반이면 왼쪽에 띄운다.
function PriceTip({ data, i, px, view }: { data: CaseChart; i: number; px: number; view: number }) {
  const [y, m, d] = data.dates[i].split("-").map(Number);
  const wd = WEEK[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  const c = data.c[i];
  const prev = i > 0 ? data.c[i - 1] : null;
  const chg = prev ? c / prev - 1 : null;
  const cls = chg == null || chg === 0 ? "" : chg > 0 ? "up" : "down";
  const pos = px < view / 2 ? { left: px + 12 } : { right: view + AXIS_W - px + 12 };
  return (
    <div className="cc-tip" style={pos} aria-live="polite">
      <small>{`${y}.${String(m).padStart(2, "0")}.${String(d).padStart(2, "0")} (${wd})`}</small>
      <b>
        {won(c)}원
        {chg != null && <em className={cls}>{chg > 0 ? "+" : ""}{(chg * 100).toFixed(2)}%</em>}
      </b>
      <dl>
        <dt>시가</dt><dd>{won(data.o[i])}</dd>
        <dt>고가</dt><dd className="up">{won(data.h[i])}</dd>
        <dt>저가</dt><dd className="down">{won(data.l[i])}</dd>
      </dl>
    </div>
  );
}
