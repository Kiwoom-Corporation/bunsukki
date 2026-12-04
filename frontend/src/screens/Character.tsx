import { Avatar, Quote, StockLogo, TopBar } from "../components/bits";
import { hero } from "../heroes";
import { pct, upDown } from "../format";
import type { CharacterInfo, PortfolioStock, RankingRow } from "../types";

// 전체 영웅 순위에서 다른 캐릭터를 눌렀을 때: 그 캐릭터 카드 (영웅 확인 화면과 같은 모양, 계좌 정보 없음)
export default function Character({ info, portfolio, ranking, onBack, onMore }: {
  info: CharacterInfo;
  portfolio: PortfolioStock[];
  ranking: RankingRow[];
  onBack: () => void;
  onMore: () => void;
}) {
  const h = hero(info.character);
  const r = ranking.find((x) => x.key === info.key);

  return (
    <section className="screen hero-screen character">
      <TopBar onBack={onBack} />
      <div className="hero-card" style={{ background: `radial-gradient(72% 55% at 50% 55%, #fff 0%, ${h.card} 100%)` }}>
        <p className="t1">{info.title}</p>
        <p className="t2">{info.character}형</p>
        <img src={h.img} alt={info.character} />
        <Quote text={info.quote} />
      </div>

      <div className="body" style={{ marginTop: 34 }}>
        <div className="instinct">
          <b>{info.character} 본능은 · {h.instinct || info.name}</b>
          <ul>
            <li>{info.desc}</li>
            <li>매수 직전 20거래일이 '{info.name}' 모양인 매매가 많으면 이 영웅이 나와요</li>
          </ul>
        </div>

        {r && (
          <div className="box">
            <h3>지난 20거래일 수익률</h3>
            <div className="rt-row">
              <span className="n">{r.rank}</span>
              <Avatar character={r.character} />
              <span className="who"><b>{r.character}</b><small>전체 영웅 {ranking.length}명 중 {r.rank}위</small></span>
              <span className={`r ${upDown(r.ret)}`}>{pct(r.ret)}</span>
            </div>
          </div>
        )}

        <div className="box">
          <h3>이 유형이 투자한 TOP3 종목</h3>
          <div>
            {portfolio.slice(0, 3).map((p) => (
              <div className="stock" key={p.code}>
                <span className="rk">{p.rank}</span>
                <StockLogo name={p.name} code={p.code} />
                <span className="nm">{p.name}</span>
              </div>
            ))}
          </div>
          <button className="btn" onClick={onMore}>더 보기</button>
        </div>
      </div>
    </section>
  );
}
