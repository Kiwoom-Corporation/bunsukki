import { useEffect, useState } from "react";

// Figma 'Re-design · Bad Move 컬러' · 분석중 (돌아가는 원 + 진행률) → 분석 완료
export default function Analyzing({ done, onCancel }: { done: boolean; onCancel: () => void }) {
  const [pct, setPct] = useState(3);

  useEffect(() => {
    const t = setInterval(() => setPct((p) => (done ? 100 : Math.min(98, p + Math.max(1, (98 - p) / 12)))), 160);
    return () => clearInterval(t);
  }, [done]);

  return (
    <section className="screen analyzing" aria-live="polite">
      <button className="text-btn top-right" onClick={onCancel}>중단하기</button>
      <div className="spinner" aria-hidden />
      <h2>매매 성향 분석 중...</h2>
      <p className="progress">{String(Math.round(pct)).padStart(2, "0")}%</p>
    </section>
  );
}

export function Done() {
  return (
    <section className="screen done">
      <div className="done-mark" aria-hidden>
        <svg width="48" height="36" viewBox="0 0 48 36">
          <path d="M3 19l14 14L45 3" fill="none" stroke="#302746" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      <h2>매매 성향 분석 완료!</h2>
    </section>
  );
}
