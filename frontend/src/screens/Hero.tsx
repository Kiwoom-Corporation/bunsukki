import { useEffect, useState } from "react";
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

      <FlipCard data={data} />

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

// 카드 색(연한 파스텔)을 같은 색상의 진한 색으로: 뒷면 선·막대 색
function deepen(hex: string): string {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => v / 255);
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let hue = 0;
  if (d) hue = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return `hsl(${Math.round(hue * 60 + 360) % 360} 32% 36%)`;
}

// 영웅 카드: 누르면 뒤집혀서 근거(매수 직전 20거래일 흐름 · 모양별 비율)를 보여 준다
function FlipCard({ data }: { data: AnalysisResult }) {
  const t = data.hero.type;
  const h = hero(t.character);
  const [back, setBack] = useState(false);
  const [peek, setPeek] = useState(true);              // 처음 한 번 살짝 들썩여서 뒤집을 수 있다는 걸 알려 줌
  useEffect(() => {
    const id = setTimeout(() => setPeek(false), 1300);
    return () => clearTimeout(id);
  }, []);
  const bg = `radial-gradient(72% 55% at 50% 55%, #fff 0%, ${h.card} 100%)`;
  const ink = deepen(h.card);
  const flip = () => { setPeek(false); setBack((b) => !b); };

  return (
    <>
      <div className={`flip ${back ? "on" : ""} ${peek ? "peek" : ""}`} role="button" tabIndex={0} aria-pressed={back}
           aria-label={back ? "캐릭터 카드 보기" : "이 유형으로 분류된 근거 보기"} onClick={flip}
           onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } }}>
        <div className="flip-inner">
          <div className="hero-card" style={{ background: bg }}>
            <p className="t1">{t.title}</p>
            <p className="t2">{t.character}형</p>
            <img src={h.img} alt={t.character} />
            <Quote text={t.quote} />
          </div>
          <div className="hero-card flip-back" style={{ background: bg }} aria-hidden={!back}>
            <Evidence data={data} ink={ink} />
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
  const top = data.hero.type_table.slice(0, 3);
  const mx = Math.max(...top.map((x) => x.share), 1);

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
      <p className="ev-bars-title">전체 매수 {t.total}건 중 모양별 비율</p>
      {top.map((x, k) => (
        <div className={`ev-bar ${k ? "" : "me"}`} key={x.key}>
          <span className="nm">{x.character} · {x.name.replace(/형$/, "")}</span>
          <span className="track"><span style={{ width: `${(x.share / mx) * 100}%`, background: ink, opacity: k ? 0.35 : 1 }} /></span>
          <b>{x.share}%</b>
        </div>
      ))}
    </>
  );
}
