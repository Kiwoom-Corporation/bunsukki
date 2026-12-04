import { hero } from "../heroes";

// Figma 최종 · 랜딩
const BUBBLES: { c: string; x: number; y: number; s: number }[] = [
  { c: "관우", x: 50, y: 50, s: 92 },
  { c: "여포", x: 24, y: 22, s: 58 },
  { c: "유비", x: 7, y: 58, s: 50 },
  { c: "조자룡", x: 25, y: 86, s: 46 },
  { c: "초선", x: 76, y: 22, s: 50 },
  { c: "장비", x: 92, y: 58, s: 54 },
  { c: "동탁", x: 76, y: 88, s: 40 },
];

export default function Landing({ onStart }: { onStart: () => void }) {
  return (
    <section className="screen landing">
      <div className="landing-top">
        <div className="mock-phone">
          <div className="mock-notch" />
          <svg className="mock-line" viewBox="0 0 200 80" preserveAspectRatio="none" aria-hidden>
            <path d="M0 60 C 30 20, 50 70, 80 40 S 130 10, 150 45 S 185 70, 200 20" fill="none" stroke="#f3b6b0" strokeWidth="2" />
          </svg>
        </div>
        <div className="pill-card" style={{ top: 128 }}>
          <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden>
            <path d="M3 6l7 7 4-4 7 7M21 10v6h-6" fill="none" stroke="#e5484d" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          나는 급락하는 중에 사는 경향이 보여요
        </div>
        <div className="pill-card" style={{ top: 194 }}>
          <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden>
            <path d="M3 18l7-7 4 4 7-7M21 14V8h-6" fill="none" stroke="#e5484d" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          나는 최고가를 넘으면 사는 경향이 보여요
        </div>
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
      <h1 className="brand">영웅본색</h1>
      <p className="brand-sub">차트 패턴을 기반으로 알아보는<br />나의 매매 성향</p>
      <button className="btn pill" onClick={onStart}>시작하기</button>
    </section>
  );
}
