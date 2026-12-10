import { useId } from "react";
import { BACKS } from "../backs";

// 영웅 카드 뒷면 두 가지 (Figma '뒷면 · 급등 후 고점 유지형').
//   PatternBack: 전체 영웅 순위에서 고른 캐릭터 → 대표 곡선 + 세부 차트 패턴
//   FlowBack:    내 영웅 → 내 매수들의 매수 직전 20거래일 흐름만 간단하게

function Titles({ character, name }: { character: string; name: string }) {
  return (
    <>
      <p className="cb-t1">{character} 본능은</p>
      <p className="cb-t2">{name}</p>
    </>
  );
}

export function PatternBack({ shapeKey, character, name, desc }: {
  shapeKey: string; character: string; name: string; desc?: string;
}) {
  const b = BACKS[shapeKey];
  const gid = useId();
  if (!b) {   // 예전 결과에 남아 있는 형: 그림 없이 이름과 설명만
    return (
      <div className="cb cb-pattern">
        <Titles character={character} name={name} />
        {desc && <p className="cb-sub">{desc}</p>}
      </div>
    );
  }
  const [ex, ey] = b.end;
  return (
    <div className="cb cb-pattern" style={{ "--accent": b.accent } as React.CSSProperties}>
      <Titles character={character} name={name} />
      <svg className="cb-curve" viewBox="0 0 331 98" aria-hidden>
        <defs>
          <linearGradient id={gid} x1="154" y1={b.grad[0]} x2="154" y2="98" gradientUnits="userSpaceOnUse">
            <stop stopColor={b.accent} stopOpacity={b.grad[1]} />
            <stop offset="1" stopColor={b.accent} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={`${b.curve}V98H4Z`} fill={`url(#${gid})`} />
        <path d={b.curve} fill="none" stroke={b.accent} strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx={ex} cy={ey} r="4.5" fill="#302746" />
        <text x="311" y={ey} dominantBaseline="central" fontSize="11" fontWeight="700" letterSpacing="-.22" fill="#302746">매수</text>
      </svg>
      <p className="cb-sub">{b.sub}</p>
      <p className="cb-div">세부 차트 패턴</p>
      <div className="cb-grid">
        {b.patterns.map((p) => (
          <div key={p.name} className="cb-box" style={{ background: b.box, borderColor: b.boxLine }}>
            <svg viewBox="0 0 88 46" aria-hidden>
              <path d={p.d} fill="none" stroke="#34343b" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>{p.name}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// lines: 이 형으로 분류된 내 매수들의 매수 직전 20거래일 선 (정규화한 모양)
export function FlowBack({ shapeKey, character, name, lines, n, total, share }: {
  shapeKey: string; character: string; name: string; lines: number[][]; n: number; total: number; share: number;
}) {
  const color = BACKS[shapeKey]?.line ?? "#302746";
  const len = lines[0]?.length ?? 0;
  // Figma 차트 288×120: 선은 x 4.1~251, y 6.4~113.6 안에, 오른쪽은 '매수' 글자 자리
  const x0 = 4.11, x1 = 250.97, y0 = 6.4, y1 = 113.6;
  const all = lines.flat();
  const lo = Math.min(...all), hi = Math.max(...all), rng = hi - lo || 1;
  const X = (i: number) => x0 + ((x1 - x0) * i) / Math.max(1, len - 1);
  const Y = (v: number) => y0 + ((hi - v) / rng) * (y1 - y0);
  const path = (l: number[]) => l.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join("");
  const avg = Array.from({ length: len }, (_, i) => lines.reduce((s, l) => s + l[i], 0) / lines.length);

  return (
    <div className="cb cb-flow">
      <Titles character={character} name={name} />
      {len > 1 && (
        <svg className="cb-chart" viewBox="0 0 288 120" aria-hidden>
          {lines.map((l, k) => (
            <path key={k} d={path(l)} fill="none" stroke={color} strokeOpacity=".14" strokeWidth=".96" />
          ))}
          <path d={path(avg)} fill="none" stroke={color} strokeWidth="2.56" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx={X(len - 1)} cy={Y(avg[len - 1])} r="3.6" fill="#302746" />
          <text x={X(len - 1) + 11.5} y={Y(avg[len - 1])} dominantBaseline="central" fontSize="8.8" fontWeight="700"
                letterSpacing="-.176" fill="#302746">매수</text>
        </svg>
      )}
      <p className="cb-f1">매수 직전 20거래일 흐름</p>
      <p className="cb-f2">'{name}'으로 분류된 매수<br />{total}건 중 {n}건 ({share}%)</p>
    </div>
  );
}
