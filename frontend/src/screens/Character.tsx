import { Avatar, StockLogo, TopBar } from "../components/bits";
import { SHAPE_LINES, shapeLabel, shapePath } from "../shapes";
import { FlipCard } from "./Hero";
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
      <FlipCard t={info} back={(ink) => <ShapeEvidence info={info} ink={ink} />} />

      <div className="body" style={{ marginTop: 28 }}>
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

// 다른 영웅 카드 뒷면: 내 매수 기록이 없으니, 이 영웅이 나오는 매수 직전 20거래일 '대표 모양'으로 설명
function ShapeEvidence({ info, ink }: { info: CharacterInfo; ink: string }) {
  const h = hero(info.character);
  const v = SHAPE_LINES[info.key];
  const W = 280, H = 150, px = 12, py = 16;
  const endX = W - px, endY = v ? py + (1 - v[v.length - 1]) * (H - 2 * py) : 0;
  return (
    <>
      <p className="ev-why" style={{ color: ink }}>{info.character}형은 어떤 매매일까?</p>
      <p className="ev-title">매수 직전 20거래일 흐름</p>
      <p className="ev-sub">'{info.name}' 대표 모양 · 이런 차트에서 샀어요</p>
      {v && (
        <>
          <svg viewBox={`0 0 ${W + 34} ${H}`} width="100%" className="ev-chart" aria-hidden>
            <path d={shapePath(v, W, H, px, py)} fill="none" stroke={ink} strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx={endX} cy={endY} r="4.5" fill="#f04452" />
            <text x={endX + 7} y={endY + 4} fontSize="11" fill="#f04452" fontWeight="700">매수</text>
          </svg>
          <div className="ev-axis"><span>20거래일 전</span><span>{shapeLabel(info.name)}</span></div>
        </>
      )}
      <div className="ev-instinct">
        <b>{info.character} 본능은 · {h.instinct || info.name}</b>
        <ul>
          <li>{info.desc}</li>
          <li>매수 직전 20거래일이 '{info.name}' 모양인 매매가 많으면 이 영웅이 나와요</li>
        </ul>
      </div>
    </>
  );
}
