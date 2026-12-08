import { hero } from "../heroes";
import { Chevron } from "../components/bits";

// Figma 'Re-design · Bad Move 컬러' · 랜딩
const BUBBLES: { c: string; x: number; y: number; s: number }[] = [
  { c: "여포", x: 50, y: 50, s: 115 },
  { c: "관우", x: 23, y: 24, s: 72 },
  { c: "유비", x: 6, y: 62, s: 62 },
  { c: "장비", x: 28, y: 86, s: 54 },
  { c: "조조", x: 76, y: 22, s: 62 },
  { c: "동탁", x: 94, y: 58, s: 70 },
  { c: "사마의", x: 74, y: 84, s: 46 },
];

// 목업 폰 안의 캔들 (장식)
const CANDLES = [38, 30, 44, 52, 40, 58, 66, 54, 48, 60, 72, 64, 50, 42, 56, 68, 80, 70, 62, 76];

export default function Landing({ onStart, onMyPage }: { onStart: () => void; onMyPage?: () => void }) {
  return (
    <section className="screen landing">
      <div className="landing-top">
        <div className="mock-phone">
          <div className="mock-notch" />
          <svg className="mock-line" viewBox="0 0 220 100" preserveAspectRatio="none" aria-hidden>
            {CANDLES.map((v, i) => {
              const up = i === 0 || v >= CANDLES[i - 1];
              const col = up ? "#f04452" : "#3182f6";
              const x = 8 + i * 10.6;
              return (
                <g key={i}>
                  <line x1={x} x2={x} y1={100 - v - 9} y2={100 - v + 15} stroke={col} strokeWidth="1" />
                  <rect x={x - 2.4} y={100 - v - 3} width="4.8" height="12" fill={col} />
                </g>
              );
            })}
          </svg>
        </div>
        <span className="sticker" style={{ top: 126, left: 45, background: "#c18ea1", transform: "rotate(-4deg)" }}>
          나는 급락하는 중에 사는 경향이 보여요
        </span>
        <span className="sticker" style={{ top: 196, right: 38, background: "#e6ebc3", transform: "rotate(4deg)" }}>
          나는 최고가를 넘으면 사는 경향이 보여요
        </span>
        <span className="sticker" style={{ top: 286, left: 60, background: "#e1ccd5", transform: "rotate(-2deg)" }}>
          나는 데드크로스에 바로 파는 경향이 보여요
        </span>
      </div>
      <div className="bubbles">
        {BUBBLES.map((b) => {
          const h = hero(b.c);
          return (
            <span key={b.c} className="bubble"
                  style={{ left: `${b.x}%`, top: `${b.y}%`, width: b.s, height: b.s, background: h.ava }}>
              <img src={h.img} alt={b.c} />
            </span>
          );
        })}
      </div>
      <h1 className="brand"><span className="hl">영웅본색</span></h1>
      <p className="brand-sub">차트 패턴을 기반으로 알아보는<br />나의 매매 성향</p>
      <button className="btn pill" onClick={onStart}>성향 분석하기</button>
      {onMyPage && <button className="link" onClick={onMyPage}>마이페이지 <Chevron /></button>}
      <p className="landing-foot">영웅본색 서비스를 이용하기 위해서는 키움증권 계좌가 필요해요.</p>
    </section>
  );
}
