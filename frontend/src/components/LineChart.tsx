import { useEffect, useId, useRef, useState } from "react";

interface Props {
  values: number[];
  height?: number;
  stroke: string;
  fill: string; // 영역 색 (위→아래로 옅어짐)
  zero?: boolean; // 0 기준 점선 (누적 수익률용)
  marks?: number[]; // 빨간 점을 찍을 인덱스 (매수일 등)
  markColor?: string;
  endDot?: boolean;
  yLabels?: (v: number) => string; // 오른쪽 축 눈금 3개
}

// 실제 폭을 재서 그리는 선 그래프 (점·글자가 늘어나지 않게). 외부 차트 라이브러리 없음.
export default function LineChart({
  values,
  height = 60,
  stroke,
  fill,
  zero = false,
  marks = [],
  markColor = "#f04452",
  endDot = true,
  yLabels,
}: Props) {
  const gid = useId().replace(/:/g, "");
  const ref = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(320);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(80, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const H = height;
  const padR = yLabels ? 34 : 4;
  const pad = 4;
  let body = null;
  if (values.length >= 2) {
    let lo = Math.min(...values);
    let hi = Math.max(...values);
    if (zero) {
      lo = Math.min(lo, 0);
      hi = Math.max(hi, 0);
    }
    const rng = hi - lo || 1;
    const X = (i: number) => pad + (i * (W - pad - padR)) / (values.length - 1);
    const Y = (v: number) => pad + ((hi - v) / rng) * (H - 2 * pad);
    const pts = values.map((v, i) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(" ");
    const base = zero ? Y(0) : H;
    const last = values.length - 1;
    const ticks = yLabels ? [hi, (hi + lo) / 2, lo] : [];
    body = (
      <>
        <defs>
          <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={fill} stopOpacity="1" />
            <stop offset="1" stopColor={fill} stopOpacity="0.15" />
          </linearGradient>
        </defs>
        <polygon points={`${X(0)},${base} ${pts} ${X(last)},${base}`} fill={`url(#${gid})`} />
        {zero && (
          <line x1={pad} x2={W - padR} y1={Y(0)} y2={Y(0)} stroke={stroke} strokeOpacity=".45" strokeDasharray="3 3" />
        )}
        <polyline points={pts} fill="none" stroke={stroke} strokeWidth="1.6" strokeLinejoin="round" />
        {marks.map((i) => (
          <circle key={i} cx={X(i)} cy={Y(values[i])} r="3.4" fill={markColor} />
        ))}
        {endDot && <circle cx={X(last)} cy={Y(values[last])} r="2.6" fill={stroke} />}
        {ticks.map((t, i) => (
          <text key={i} x={W - 2} y={Y(t) + (i === 0 ? 9 : i === 2 ? -2 : 3)} textAnchor="end" className="axis">
            {yLabels!(t)}
          </text>
        ))}
      </>
    );
  }
  return (
    <div ref={ref} className="line-chart">
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        {body}
      </svg>
    </div>
  );
}
