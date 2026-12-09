import LineChart from "../components/LineChart";
import { FewStocks, Note, StockLogo, TopBar } from "../components/bits";
import { hero } from "../heroes";
import { pct, upDown, won } from "../format";
import type { HeroView } from "../types";

// Figma 최종 · 이 유형과 맞는 종목
export default function MatchStocks({ view, onBack }: { view: HeroView; onBack: () => void }) {
  const t = view;
  const h = hero(t.character);
  const mine = view.ranking.find((r) => r.key === t.key);
  const up = (mine?.ret ?? 0) >= 0;

  return (
    <section className="screen match">
      <TopBar title="이 유형과 맞는 종목" onBack={onBack} />
      <div className="wrap">
        <div className="tiles">
          <div className="tile" style={{ background: h.tile }}>
            <span className="lb">{h.instinct || t.name}</span>
            <span className="nm">{t.character}</span>
            <img src={h.img} alt={t.character} />
          </div>
          <div className="tile stat">
            <div><span className="lb">20거래일 수익률 순위</span><b>{mine?.rank != null ? `${mine.rank}위` : "순위 없음"}</b></div>
            <div><span className="lb">20거래일 수익률</span><b className={upDown(mine?.ret)}>{pct(mine?.ret, 2, false)}</b></div>
          </div>
        </div>

        {mine && mine.ret == null && (
          <div className="card">
            <div className="hd"><b>영웅 수익률</b><small>20거래일 기준</small></div>
            <p className="caption">{mine.start.slice(5).replace("-", ".")}에 이 모양이던 종목이 없어요</p>
          </div>
        )}
        {mine && mine.ret != null && (
          <div className="card">
            <div className="hd"><b>영웅 수익률</b><small>20거래일 기준</small></div>
            <div className={`big ${up ? "upd" : "down"}`}>{pct(mine.ret)}</div>
            <div className="chart" style={{ background: up ? "#fdf3f2" : "#f1f5fd" }}>
              <LineChart values={mine.series} height={56} zero stroke={up ? "#b5443e" : "#2f6fd6"}
                         fill={up ? "rgba(225,110,100,.22)" : "rgba(49,130,246,.18)"} />
              <div className="axis-row"><span>{mine.dates[0]}</span><span>{mine.dates[mine.dates.length - 1]}</span></div>
            </div>
            <p className="caption">
              {mine.start.slice(5).replace("-", ".")}에 {t.character} 모양이던 {mine.holdings.length}종목(
              {mine.holdings.map((x) => x.name).join(", ")})을 그날 같은 비중으로 샀다면
            </p>
          </div>
        )}

        <div className="card top3">
          <div className="hd"><b>종목 TOP 3</b><small>{mine ? mine.end.slice(5).replace("-", ".") : view.portfolio[0]?.dates.slice(-1)[0]} 기준</small></div>
          <p className="sub">지금 차트가 {t.character} 모양과 가장 닮은 종목</p>
          {view.portfolio.slice(0, 3).map((p) => (
            <div className="it" key={p.code}>
              <div className="row">
                <span className="rk">{p.rank}</span>
                <StockLogo name={p.name} code={p.code} />
                <span className="nm">{p.name}</span>
                <span className="px">{won(p.close)}</span>
              </div>
              <div className="chart mini">
                <LineChart values={p.closes} height={34} stroke="#3d6fb6" fill="rgba(61,111,182,.16)" />
                <div className="axis-row"><span>{p.dates[0]}</span><span>일별 종가</span><span>{p.dates[p.dates.length - 1]}</span></div>
              </div>
            </div>
          ))}
          <FewStocks character={t.character} n={view.portfolio.length} />
        </div>
        <Note />
      </div>
    </section>
  );
}
