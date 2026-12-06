import { useState } from "react";
import LineChart from "../components/LineChart";
import { Note, StockLogo, TopBar } from "../components/bits";
import { hero } from "../heroes";
import { pct, upDown, won } from "../format";
import type { HeroView } from "../types";

// 형(선 모양)별 대표 모양: 20거래일 흐름을 0(아래)~1(위)로 그린 그림. 실제 가격이 아니라 모양 설명용.
const SHAPE_LINES: Record<string, number[]> = {
  breakout:   [.22, .26, .2, .25, .21, .27, .22, .24, .2, .26, .23, .25, .21, .26, .24, .3, .45, .66, .85, 1],
  stair_up:   [0, .08, .14, .14, .16, .3, .38, .4, .4, .42, .55, .62, .64, .63, .66, .8, .88, .9, .9, .92],
  rest_top:   [0, .1, .2, .32, .45, .58, .7, .8, .88, .92, .9, .93, .89, .92, .9, .93, .9, .92, .91, .92],
  v:          [1, .9, .8, .68, .56, .44, .32, .2, .1, 0, .1, .22, .34, .46, .58, .68, .78, .86, .92, .96],
  u:          [1, .82, .64, .48, .34, .22, .13, .07, .03, 0, .01, .04, .09, .17, .28, .42, .57, .72, .85, .95],
  crash_base: [1, .97, .95, .7, .42, .2, .1, .06, .09, .05, .08, .04, .07, .05, .08, .05, .07, .06, .08, .07],
  spike_back: [.2, .22, .19, .23, .21, .24, .45, .75, 1, .82, .6, .45, .36, .3, .27, .25, .26, .24, .25, .24],
  mountain:   [.1, .2, .32, .45, .58, .7, .82, .92, 1, .97, .9, .8, .68, .56, .44, .33, .23, .15, .11, .1],
  slide_stop: [1, .92, .85, .76, .68, .6, .51, .43, .35, .27, .2, .14, .1, .07, .06, .05, .06, .05, .06, .05],
  breakdown:  [.8, .76, .81, .77, .8, .76, .79, .77, .81, .78, .8, .77, .79, .76, .7, .55, .36, .18, .06, 0],
};

// 영웅 확인 → '자세히 보기': 이 유형의 모양 · 영웅 수익률 · 종목 유사도 TOP 3
export default function HeroDetail({ view, onBack }: { view: HeroView; onBack: () => void }) {
  const t = view;
  const h = hero(t.character);
  const mine = view.ranking.find((r) => r.key === t.key);
  const up = (mine?.ret ?? 0) >= 0;
  const [fav, setFav] = useState(false);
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
              <button className={`fav ${fav ? "on" : ""}`} aria-pressed={fav} aria-label="관심 영웅"
                      onClick={() => setFav(!fav)}>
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
        </div>
        <Note />
      </div>
    </section>
  );
}

// 이 유형의 대표 모양 (파란 테두리 상자)
function ShapeBox({ shapeKey, name }: { shapeKey: string; name: string }) {
  const v = SHAPE_LINES[shapeKey];
  if (!v) return null;
  const W = 300, H = 110, px = 16, py = 18;
  const X = (i: number) => px + ((W - 2 * px) * i) / (v.length - 1);
  const Y = (y: number) => py + (1 - y) * (H - 2 * py);
  // 꺾은선을 부드러운 곡선으로 (점 사이 중간점을 지나는 2차 베지어)
  let d = `M${X(0)} ${Y(v[0])}`;
  for (let i = 1; i < v.length - 1; i++) {
    const mx = (X(i) + X(i + 1)) / 2, my = (Y(v[i]) + Y(v[i + 1])) / 2;
    d += ` Q${X(i).toFixed(1)} ${Y(v[i]).toFixed(1)} ${mx.toFixed(1)} ${my.toFixed(1)}`;
  }
  d += ` L${X(v.length - 1)} ${Y(v[v.length - 1])}`;
  return (
    <div className="shape-box">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" aria-hidden>
        <path d={d} fill="none" stroke="#3182f6" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <p>{name.replace(/형$/, "")}</p>
    </div>
  );
}
