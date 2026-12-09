import { useState } from "react";
import LineChart from "../components/LineChart";
import { FewStocks, Help, Note, StockLogo, TopBar } from "../components/bits";
import { pct, won } from "../format";
import type { HeroView } from "../types";
import { ShapeEvidence } from "./Character";
import { FlipCard } from "./Hero";

// Figma 'Re-design · Bad Move 컬러' · 영웅 상세: 홈 전체 영웅 순위에서 내 영웅이 아닌 영웅을 눌렀을 때
//   영웅 카드 · 영웅 수익률 · 종목 유사도 TOP 3. 오른쪽 위 별 = 즐겨찾기
export default function HeroDetail({ view, onBack, onAll, fav, onFav }: {
  view: HeroView;
  onBack: () => void;
  onAll: () => void;     // 종목 유사도 TOP 3 → 전체 보기 (종목 구성)
  fav: boolean;          // 즐겨찾기한 영웅인지
  onFav: () => void;
}) {
  const t = view;
  const mine = view.ranking.find((r) => r.key === t.key);
  const up = (mine?.ret ?? 0) >= 0;
  const [coach, setCoach] = useState(true);
  // 영웅 수익률은 20거래일 전(start)에 고른 종목, 종목 TOP 3 는 기준일(asof)에 고른 종목이라 서로 다르다 → 날짜를 꼭 붙인다
  const md = (s?: string) => (s ? s.slice(5).replace("-", ".") : "");
  const asof = md(mine?.end) || view.portfolio[0]?.dates.slice(-1)[0] || "";

  return (
    <section className="screen detail">
      <TopBar title="영웅 상세" onBack={onBack}
              right={
                <span className="fav-wrap">
                  <button className={`fav ${fav ? "on" : ""}`} aria-pressed={fav} aria-label="즐겨찾기"
                          onClick={() => { setCoach(false); onFav(); }}>
                    <svg viewBox="0 0 24 24" aria-hidden>
                      <path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" />
                    </svg>
                  </button>
                  {coach && (
                    <button className="coach right" onClick={() => setCoach(false)}>
                      <b>관심 있는 영웅을 저장해 보세요!</b>
                      <small>순위 변동과 수익률 소식을 알려드려요.</small>
                    </button>
                  )}
                </span>
              } />

      {t.title != null && t.quote != null && (
        <div className="sec">
          {/* 영웅 확인 화면처럼 카드를 누르면 뒤집혀서 이 유형의 대표 모양과 설명을 보여 준다 */}
          <FlipCard t={{ title: t.title, character: t.character, quote: t.quote }}
                    back={(ink) => (
                      <ShapeEvidence ink={ink} info={{ key: t.key, name: t.name, character: t.character,
                                                        title: t.title ?? "", quote: t.quote ?? "", desc: t.desc ?? "" }} />
                    )} />
        </div>
      )}

      {mine && (
        <div className="sec">
          <h3 className="sec-title">
            영웅 수익률 <Help text={`${md(mine.start)}에 ${t.character} 모양이던 종목을 같은 비중으로 샀을 때의 20거래일 수익률이에요.`} />
          </h3>
          {mine.ret == null ? (
            <div className="card">
              <ul className="bullets"><li>{md(mine.start)}에 이 모양이던 종목이 없어요</li></ul>
            </div>
          ) : (
          <div className="card">
            <div className={`big ${up ? "up" : "down"}`}>{pct(mine.ret)}</div>
            <LineChart values={mine.series} height={70} zero endDot={false} stroke={up ? "#f04452" : "#3182f6"}
                       fill={up ? "rgba(240,68,82,.16)" : "rgba(49,130,246,.16)"} />
            <div className="axis-row"><span>{mine.dates[0]}</span><span>{mine.dates[mine.dates.length - 1]}</span></div>
            <ul className="bullets">
              <li>
                {md(mine.start)}에 {t.character} 모양이던 {mine.holdings.length}종목(
                {mine.holdings.slice(0, 3).map((x) => x.name).join(", ")}
                {mine.holdings.length > 3 ? ` 외 ${mine.holdings.length - 3}종목` : ""})을 그날 같은 비중으로 샀다면
              </li>
            </ul>
          </div>
          )}
        </div>
      )}

      <div className="sec">
        <h3 className="sec-title">
          종목 유사도 TOP 3 <Help text={`${asof ? `${asof} 기준, ` : ""}최근 20거래일 차트가 ${t.character} 모양과 가장 닮은 종목이에요.`} />
        </h3>
        <div className="card top3">
          {view.portfolio.slice(0, 3).map((p) => (
            <div className="it" key={p.code}>
              <div className="row">
                <span className="rk">{p.rank}</span>
                <StockLogo name={p.name} code={p.code} size={40} />
                <span className="nm">{p.name}</span>
                <span className="px">{won(p.close)}</span>
              </div>
              <div className="mini">
                <LineChart values={p.closes} height={40} stroke="#c18ea1" fill="rgba(225,204,213,.75)" />
                <div className="axis-row"><span>{p.dates[0]}</span><span>{p.dates[p.dates.length - 1]}</span></div>
              </div>
            </div>
          ))}
          <FewStocks character={t.character} n={view.portfolio.length} />
          <button className="btn" onClick={onAll}>전체 보기</button>
        </div>
      </div>
      <Note />
    </section>
  );
}
