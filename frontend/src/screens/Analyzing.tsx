import { useEffect, useRef, useState } from "react";

// Figma 최종 · 분석 중 (카드 넘김 + 진행률) → 분석 완료
const CARDS = [
  { title: "체결 내역을 정리하고 있어요", body: "분할 매수·매도를 포지션 단위로 묶고, 결제일을 체결일로 맞춰요." },
  { title: "15가지 매매 습관을 확인해요", body: "산 날·판 날의 차트가 우연보다 자주 겹치는 조건을 통계로 찾아요." },
  { title: "매수 직전 20거래일을 선으로 그려요", body: "그 모양을 10가지 형과 비교해 나와 닮은 영웅을 찾아요." },
];

export default function Analyzing({ done, onCancel }: { done: boolean; onCancel: () => void }) {
  const [pct, setPct] = useState(3);
  const [card, setCard] = useState(0);
  const strip = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const t = setInterval(() => setPct((p) => (done ? 100 : Math.min(98, p + Math.max(1, (98 - p) / 12)))), 160);
    return () => clearInterval(t);
  }, [done]);
  useEffect(() => {
    const t = setInterval(() => setCard((c) => (c + 1) % CARDS.length), 2200);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    const el = strip.current;
    if (el) el.scrollTo({ left: card * el.clientWidth, behavior: "smooth" });
  }, [card]);

  return (
    <section className="screen analyzing">
      <button className="text-btn top-right" onClick={onCancel}>중단하기</button>
      <div className="card-strip" ref={strip}>
        {CARDS.map((c, i) => (
          <div className="tip-card-wrap" key={i}>
            <div className="tip-card">
              <TipArt i={i} />
            </div>
          </div>
        ))}
      </div>
      <div className="dots">
        {CARDS.map((_, i) => <i key={i} className={i === card ? "on" : ""} />)}
      </div>
      <h3 className="tip-title">{CARDS[card].title}</h3>
      <p className="tip-body">{CARDS[card].body}</p>
      <p className="progress">거래 내역 분석 중 ... {Math.round(pct)}%</p>
    </section>
  );
}

function TipArt({ i }: { i: number }) {
  const paths = [
    "M20 120 L60 90 L100 105 L140 60 L180 80 L220 40",
    "M20 60 L60 100 L100 70 L140 110 L180 50 L220 90",
    "M20 110 C 60 110, 70 50, 120 60 S 190 120, 220 40",
  ];
  return (
    <svg viewBox="0 0 240 160" className="tip-art" aria-hidden>
      <path d={paths[i]} fill="none" stroke="#3182f6" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="140" cy={i === 0 ? 60 : i === 1 ? 110 : 60} r="7" fill="#f04452" />
    </svg>
  );
}

export function Done() {
  return (
    <section className="screen done">
      <svg width="100" height="100" viewBox="0 0 100 100" aria-hidden>
        <circle cx="50" cy="50" r="50" fill="#111" />
        <path d="M30 51l14 14 27-29" fill="none" stroke="#fff" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <h2>매매 성향 분석 완료!</h2>
    </section>
  );
}
