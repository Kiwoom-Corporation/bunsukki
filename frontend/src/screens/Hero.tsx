import { useEffect, useState, type ReactNode } from "react";
import { Avatar, FewStocks, Help, Note, Quote, StockLogo } from "../components/bits";
import { hero, USER_NAME } from "../heroes";
import { pct, upDown } from "../format";
import type { AnalysisResult, PortfolioStock, RankingRow } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 영웅 확인
export default function Hero({ data, fav, onFav, onExit, onMore, onRanking }: {
  data: AnalysisResult;
  fav: boolean;          // 이 영웅을 즐겨찾기했는지
  onFav: () => void;
  onExit: () => void;    // 집 아이콘 → 홈
  onMore: () => void;
  onRanking: () => void;
}) {
  const t = data.hero.type;
  const acc = data.account;
  const [coach, setCoach] = useState(true);   // 즐겨찾기 안내 말풍선: 화면에 들어오면 뜨고, 말풍선이나 별을 누르면 사라진다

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
      <div className="hero-top">
        <h1><span className="hl">{USER_NAME}님의 매매 성향</span></h1>
        <button className="home-btn" onClick={onExit} aria-label="홈으로">
          <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden fill="none" stroke="#261e31" strokeWidth="1.8"
               strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 10.5L12 3l9 7.5V21H3z" />
            <path d="M9.5 21v-6h5v6" />
          </svg>
        </button>
      </div>
      <p className="acct">{acc.broker} · {acc.label}{acc.masked ? `(${acc.masked})` : ""}</p>

      <FlipCard t={t} back={(ink) => <Evidence data={data} ink={ink} />} />

      <div className="pills-wrap">
        {coach && (
          <button className="coach" onClick={() => setCoach(false)} aria-label="안내 닫기">
            <b>관심 있는 영웅을 저장해 보세요!</b>
            <small>순위 변동과 수익률 소식을 알려드려요.</small>
          </button>
        )}
        <div className="pills">
          <button className={`pill-btn ${fav ? "on" : ""}`} aria-pressed={fav} aria-label="즐겨찾기"
                  onClick={() => { setCoach(false); onFav(); }}>
            <svg viewBox="0 0 24 24" aria-hidden>
              <path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" />
            </svg>
            {5 + (fav ? 1 : 0)}
          </button>
          <button className="pill-btn" onClick={share}>
            <svg viewBox="0 0 24 24" aria-hidden>
              <path d="M12 15V3m0 0l-4 4m4-4l4 4M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7" />
            </svg>
            공유하기
          </button>
        </div>
      </div>

      <HeroSections character={t.character} row={data.ranking.find((r) => r.key === t.key)} total={data.ranking.length}
                    portfolio={data.hero.portfolio} onRanking={onRanking} onMore={onMore} />
      <Note />
    </section>
  );
}

// 영웅 카드 아래 두 묶음: 영웅 순위(이 영웅 한 줄) · 종목 유사도 TOP 3. 내 영웅 · 다른 영웅 화면이 같이 쓴다.
export function HeroSections({ character, row, total, portfolio, onRanking, onMore }: {
  character: string;
  row?: RankingRow;
  total: number;
  portfolio: PortfolioStock[];
  onRanking?: () => void;
  onMore: () => void;
}) {
  const top = portfolio.slice(0, 3);
  return (
    <>
      {row && (
        <div className="sec">
          <h3 className="sec-title">영웅 순위 <Help text="이 영웅 모양이던 종목을 20거래일 전에 같은 비중으로 샀을 때의 수익률 순위예요" /></h3>
          <div className="card stack">
            <div className="rt-row">
              <span className="n">{row.rank ?? "–"}</span>
              <Avatar character={row.character} />
              <span className="who"><b>{row.character}</b>
                <small>{row.rank != null ? `전체 영웅 ${total}명 중 ${row.rank}위` : `${row.start.slice(5).replace("-", ".")}에 이 모양이던 종목이 없어요`}</small></span>
              <span className={`r ${upDown(row.ret)}`}>{row.rank != null ? pct(row.ret) : "순위 없음"}</span>
            </div>
            {onRanking && <button className="btn" onClick={onRanking}>전체 순위 확인하기</button>}
          </div>
        </div>
      )}
      <div className="sec">
        <h3 className="sec-title">종목 유사도 TOP 3</h3>
        <div className="card stack">
          {top.map((p, i) => (
            <StockRows key={p.code} p={p} first={i === 0} />
          ))}
          <FewStocks character={character} n={portfolio.length} />
          <button className="btn" onClick={onMore}>자세히 보기</button>
        </div>
      </div>
    </>
  );
}

function StockRows({ p, first }: { p: PortfolioStock; first: boolean }) {
  return (
    <>
      {!first && <hr className="divider" />}
      <div className="srow">
        <span className="rk">{p.rank}</span>
        <StockLogo name={p.name} code={p.code} size={40} />
        <span className="who"><b>{p.name}</b><small>KOSPI · {p.code}</small></span>
        <span className="val">{Number.isFinite(p.score) ? `${p.score.toFixed(1)}%` : "-"}</span>
      </div>
    </>
  );
}

// 영웅 카드 앞면 (색 카드 · 제목 · 이름 · 그림 · 한마디). 영웅 상세에서도 쓴다.
export function HeroFace({ t }: { t: { title: string; character: string; quote: string } }) {
  const h = hero(t.character);
  return (
    <div className="hero-card" style={{ background: h.card }}>
      <p className="t1">{t.title}</p>
      <p className="t2">{t.character}</p>
      <img src={h.img} alt={t.character} />
      <Quote text={t.quote} />
    </div>
  );
}

// 카드 색(연한 파스텔)을 같은 색상의 진한 색으로: 뒷면 선·막대 색
export function deepen(hex: string): string {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => v / 255);
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let hue = 0;
  if (d) hue = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return `hsl(${Math.round(hue * 60 + 360) % 360} 32% 36%)`;
}

// 영웅 카드: 누르면 뒤집혀서 근거(매수 직전 20거래일 흐름 · 캐릭터 설명)를 보여 준다
//   내 영웅(근거 = 내 매수들)과 다른 영웅(근거 = 대표 모양) 모두 이 카드를 쓴다 → back 에 뒷면 내용
export function FlipCard({ t, back: renderBack }: {
  t: { title: string; character: string; quote: string };
  back: (ink: string) => ReactNode;
}) {
  const h = hero(t.character);
  const [back, setBack] = useState(false);
  const [peek, setPeek] = useState(true);              // 처음 한 번 살짝 들썩여서 뒤집을 수 있다는 걸 알려 줌
  useEffect(() => {
    const id = setTimeout(() => setPeek(false), 1300);
    return () => clearTimeout(id);
  }, []);
  const ink = deepen(h.card);
  const flip = () => { setPeek(false); setBack((b) => !b); };

  return (
    <>
      <div className={`flip ${back ? "on" : ""} ${peek ? "peek" : ""}`} role="button" tabIndex={0} aria-pressed={back}
           aria-label={back ? "캐릭터 카드 보기" : "이 유형으로 분류된 근거 보기"} onClick={flip}
           onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } }}>
        <div className="flip-inner">
          <HeroFace t={t} />
          <div className="hero-card flip-back" style={{ background: h.card }} aria-hidden={!back}>
            {renderBack(ink)}
          </div>
        </div>
      </div>
      <p className="flip-hint">{back ? "카드를 눌러 캐릭터 보기" : "카드를 눌러 근거 보기"} ↻</p>
    </>
  );
}

function Evidence({ data, ink }: { data: AnalysisResult; ink: string }) {
  const t = data.hero.type;
  const lines = data.hero.matches
    .filter((m) => m.shape.key === t.key && m.line?.length)
    .map((m) => m.line!.map((v) => v ?? 0));
  const h = hero(t.character);

  const n = lines[0]?.length ?? 0;
  const W = 280, H = 150, pl = 4, pr = 36, pt = 8, pb = 8;
  const all = lines.flat();
  const lo = Math.min(...all), hi = Math.max(...all), rng = hi - lo || 1;
  const X = (i: number) => pl + ((W - pl - pr) * i) / Math.max(1, n - 1);
  const Y = (v: number) => pt + ((hi - v) / rng) * (H - pt - pb);
  const path = (l: number[]) => l.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join("");
  const avg = Array.from({ length: n }, (_, i) => lines.reduce((s, l) => s + l[i], 0) / lines.length);

  return (
    <>
      <p className="ev-why" style={{ color: ink }}>왜 {t.character}형일까?</p>
      <p className="ev-title">매수 직전 20거래일 흐름</p>
      <p className="ev-sub">'{t.name}'으로 분류된 매수 {lines.length}건 · 굵은 선이 평균</p>
      {n > 1 && (
        <>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" className="ev-chart" aria-hidden>
            {lines.map((l, k) => (
              <path key={k} d={path(l)} fill="none" stroke={ink} strokeOpacity=".14" strokeWidth="1.2" />
            ))}
            <path d={path(avg)} fill="none" stroke={ink} strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx={X(n - 1)} cy={Y(avg[n - 1])} r="4.5" fill="#f04452" />
            <text x={X(n - 1) + 7} y={Y(avg[n - 1]) + 4} fontSize="11" fill="#f04452" fontWeight="700">매수</text>
          </svg>
          <div className="ev-axis"><span>20거래일 전</span><span>매수 전날</span></div>
        </>
      )}
      <div className="ev-instinct">
        <b>{t.character} 본능은 · {h.instinct || t.name}</b>
        <ul>
          <li>{t.desc}</li>
          <li>매수 직전 20거래일이 '{t.name}' 모양 · {t.total}건 중 {t.n}건({t.share}%)</li>
        </ul>
      </div>
    </>
  );
}
