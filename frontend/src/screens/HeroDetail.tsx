import LineChart from "../components/LineChart";
import { FewStocks, Note, StockLogo, TopBar } from "../components/bits";
import { hero } from "../heroes";
import { pct, upDown, won } from "../format";
import type { HeroView } from "../types";
import { SHAPE_LINES, ShapeLine, shapeLabel } from "../shapes";

// 영웅 확인 → '자세히 보기': 이 유형의 모양 · 영웅 수익률 · 종목 유사도 TOP 3
export default function HeroDetail({ view, onBack, fav, onFav }: {
  view: HeroView;
  onBack: () => void;
  fav: boolean;          // 즐겨찾기한 영웅인지
  onFav: () => void;
}) {
  const t = view;
  const h = hero(t.character);
  const mine = view.ranking.find((r) => r.key === t.key);
  const up = (mine?.ret ?? 0) >= 0;
  // 영웅 수익률은 20거래일 전(start)에 고른 종목, 종목 TOP 3 는 기준일(asof)에 고른 종목이라 서로 다르다 → 날짜를 꼭 붙인다
  const md = (s?: string) => (s ? s.slice(5).replace("-", ".") : "");
  const asof = md(mine?.end) || view.portfolio[0]?.dates.slice(-1)[0] || "";

  return (
    <section className="screen match detail">
      <TopBar title="이 유형과 맞는 종목" onBack={onBack} />
      <div className="wrap">
        <div className="tiles">
          <div className="tile" style={{ background: h.tile }}>
            <span className="lb">{h.instinct || t.name}</span>
            <span className="nm">
              {t.character}
              <button className={`fav ${fav ? "on" : ""}`} aria-pressed={fav} aria-label="즐겨찾기"
                      onClick={onFav}>
                <svg viewBox="0 0 24 24" aria-hidden>
                  <path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" />
                </svg>
              </button>
            </span>
            <img src={h.img} alt={t.character} />
          </div>
          <div className="tile stat">
            <div><span className="lb">20거래일 수익률 순위</span><b>{mine?.rank ?? "-"}위</b></div>
            <div><span className="lb">20거래일 수익률</span><b className={upDown(mine?.ret)}>{pct(mine?.ret, 2, false)}</b></div>
          </div>
        </div>

        <ShapeBox shapeKey={t.key} name={t.name} />

        {mine && (
          <div className="card">
            <div className="hd"><b>영웅 수익률</b><small>20거래일 기준</small></div>
            <div className={`big ${up ? "up" : "down"}`}>{pct(mine.ret)}</div>
            <LineChart values={mine.series} height={70} zero endDot={false} stroke={up ? "#c2453f" : "#2f6fd6"}
                       fill={up ? "rgba(225,110,100,.20)" : "rgba(49,130,246,.16)"} />
            <div className="axis-row"><span>{mine.dates[0]}</span><span>{mine.dates[mine.dates.length - 1]}</span></div>
            <ul className="bullets">
              <li>
                {md(mine.start)}에 {t.character} 모양이던 3종목({mine.holdings.map((x) => x.name).join(", ")})을
                그날 같은 비중으로 샀다면
              </li>
            </ul>
          </div>
        )}

        <div className="card sim3">
          <div className="hd"><b>종목 유사도 TOP 3</b><small>{asof} 기준</small></div>
          <p className="sub">지금 차트가 {t.character} 모양과 가장 닮은 종목</p>
          {view.portfolio.slice(0, 3).map((p) => (
            <div className="it" key={p.code}>
              <span className="rk">{p.rank}</span>
              <StockLogo name={p.name} code={p.code} size={40} />
              <span className="who"><b>{p.name}</b><small>{won(p.close)}</small></span>
              <span className="spark">
                <LineChart values={p.closes} height={34} endDot={false} stroke="#3d6fb6" fill="rgba(61,111,182,.14)" />
              </span>
            </div>
          ))}
          <FewStocks character={t.character} n={view.portfolio.length} />
        </div>
        <Note />
      </div>
    </section>
  );
}

// 이 유형의 대표 모양 (파란 테두리 상자)
function ShapeBox({ shapeKey, name }: { shapeKey: string; name: string }) {
  if (!SHAPE_LINES[shapeKey]) return null;
  return (
    <div className="shape-box">
      <ShapeLine shapeKey={shapeKey} />
      <p>{shapeLabel(name)}</p>
    </div>
  );
}
