import { useState } from "react";
import { Avatar, Quote, StockLogo } from "../components/bits";
import { hero, USER_NAME } from "../heroes";
import { pct } from "../format";
import type { AnalysisResult } from "../types";

// Figma 최종 · 영웅 확인
export default function Hero({ data, onExit, onMore, onRanking }: {
  data: AnalysisResult;
  onExit: () => void;
  onMore: () => void;
  onRanking: () => void;
}) {
  const t = data.hero.type;
  const h = hero(t.character);
  const [liked, setLiked] = useState(false);
  const acc = data.account;

  const share = async () => {
    const text = `나의 매매 성향은 '${t.character}형' — ${t.title} (영웅본색)`;
    try {
      if (navigator.share) await navigator.share({ title: "영웅본색", text, url: location.origin });
      else await navigator.clipboard.writeText(`${text} ${location.origin}`);
    } catch {
      /* 사용자가 취소 */
    }
  };

  return (
    <section className="screen hero-screen">
      <button className="text-btn top-right" onClick={onExit}>나가기</button>
      <p className="acct">{acc.broker} · {acc.label}{acc.masked ? `(${acc.masked})` : ""}</p>
      <h2 className="hello">{USER_NAME}님의 매매 성향은</h2>

      <div className="hero-card" style={{ background: `radial-gradient(72% 55% at 50% 55%, #fff 0%, ${h.card} 100%)` }}>
        <p className="t1">{t.title}</p>
        <p className="t2">{t.character}형</p>
        <img src={h.img} alt={t.character} />
        <Quote text={t.quote} />
      </div>

      <div className="pills">
        <button className={`pill-btn ${liked ? "liked" : ""}`} onClick={() => setLiked(!liked)}>
          <svg viewBox="0 0 24 24" aria-hidden>
            <path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />
          </svg>
          {5 + (liked ? 1 : 0)}
        </button>
        <button className="pill-btn" onClick={share}>
          <svg viewBox="0 0 24 24" aria-hidden>
            <path d="M12 15V3m0 0l-4 4m4-4l4 4M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7" fill="none" />
          </svg>
          공유하기
        </button>
      </div>

      <div className="body">
        <div className="instinct">
          <b>{t.character} 본능은 · {h.instinct || t.name}</b>
          <ul>
            <li>{t.desc}</li>
            <li>매수 직전 20거래일이 '{t.name}' 모양 · {t.total}건 중 {t.n}건({t.share}%)</li>
          </ul>
        </div>

        <div className="box">
          <h3>이 유형이 투자한 TOP3 종목</h3>
          <div>
            {data.hero.portfolio.slice(0, 3).map((p) => (
              <div className="stock" key={p.code}>
                <span className="rk">{p.rank}</span>
                <StockLogo name={p.name} code={p.code} />
                <span className="nm">{p.name}</span>
              </div>
            ))}
          </div>
          <button className="btn" onClick={onMore}>더 보기</button>
        </div>

        <div className="box">
          <h3>지난 20거래일 수익률 순위</h3>
          <div className="rt-head"><span>순위</span><span>팀</span><span>수익률</span></div>
          {data.ranking.slice(0, 3).map((r) => (
            <div className="rt-row" key={r.key}>
              <span className="n">{r.rank}</span>
              <Avatar character={r.character} />
              <span className="who"><b>{r.character}</b><small>{hero(r.character).instinct || r.name}</small></span>
              <span className={`r ${r.ret >= 0 ? "upd" : "down"}`}>{pct(r.ret, 2, false)}</span>
            </div>
          ))}
          <button className="btn" onClick={onRanking}>전체 순위 확인하기</button>
        </div>
      </div>
    </section>
  );
}
