import { useEffect, useRef, useState } from "react";
import type { TendencyStock } from "../types";

type Candle = NonNullable<TendencyStock["candle"]>;

// 캔들(봉) 차트: 빨강 = 종가가 시가보다 높은 날(양봉), 파랑 = 낮은 날(음봉)
// trigger(조건이 생긴 날)는 노란 띠, trade(매매한 날)는 아래 화살표
export default function CandleChart({ data, side, height = 170 }: { data: Candle; side: "buy" | "sell"; height?: number }) {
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
  const padT = 8, padB = 22, padR = 4, padL = 4;
  const lo = Math.min(...data.l), hi = Math.max(...data.h);
  const rng = hi - lo || 1;
  const step = (W - padL - padR) / n;
  const bw = Math.max(2, Math.min(9, step * 0.62));
  const X = (i: number) => padL + step * (i + 0.5);
  const Y = (v: number) => padT + ((hi - v) / rng) * (height - padT - padB);
  const tradeColor = side === "buy" ? "#f04452" : "#3182f6";

  return (
    <div ref={ref} className="candle-chart">
      <svg width={W} height={height} viewBox={`0 0 ${W} ${height}`}>
        {data.trigger >= 0 && (
          <rect x={X(data.trigger) - step / 2} y={padT - 4} width={step} height={height - padT - padB + 8}
                fill="#ffd54a" opacity=".35" rx="3" />
        )}
        {data.c.map((c, i) => {
          const o = data.o[i];
          const up = c >= o;
          const col = up ? "#f04452" : "#3182f6";
          const top = Y(Math.max(o, c));
          const h = Math.max(1, Math.abs(Y(o) - Y(c)));
          return (
            <g key={i}>
              <line x1={X(i)} x2={X(i)} y1={Y(data.h[i])} y2={Y(data.l[i])} stroke={col} strokeWidth="1" />
              <rect x={X(i) - bw / 2} y={top} width={bw} height={h} fill={col} />
            </g>
          );
        })}
        <path d={`M${X(data.trade)} ${height - padB + 4} l-5 8 h10 z`} fill={tradeColor} />
        <text x={X(data.trade)} y={height - 2} textAnchor="middle" className="axis" style={{ fill: tradeColor }}>
          {side === "buy" ? "매수" : "매도"}
        </text>
      </svg>
    </div>
  );
}
