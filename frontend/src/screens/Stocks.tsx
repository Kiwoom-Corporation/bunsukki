import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Chevron, FewStocks, Help, Note, StockLogo, TopBar } from "../components/bits";
import { won } from "../format";
import type { ChangesResponse, HeroView, PortfolioStock, StockDetail } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 영웅 상세 · 종목 구성 (영웅 상세 → '전체 보기')
//   전체: 지금 차트가 이 영웅 모양으로 판정된(유사도 80 이상 편입, 75 이하 퇴출) 종목 전부, 유사도순. 종목을 누르면 종목 상세 시트
//   종목 구성 변경 내역: 매일 스냅샷의 종목 구성을 전날과 비교한 편입(+)·제외(−). ‹ 날짜 ▾ › 로 바뀐 날을 하루씩 본다
export default function Stocks({ view, onBack }: { view: HeroView; onBack: () => void }) {
  const asof = view.portfolio[0]?.dates.slice(-1)[0] ?? "";
  const [res, setRes] = useState<ChangesResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [day, setDay] = useState(0);        // 변경 내역에서 보고 있는 날 (0 = 가장 최근에 바뀐 날)
  const [cal, setCal] = useState(false);    // 날짜 달력 열림
  const calRef = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!cal) return;
    const out = (e: Event) => { if (!calRef.current?.contains(e.target as Node)) setCal(false); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setCal(false);
    document.addEventListener("pointerdown", out);
    window.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out); window.removeEventListener("keydown", esc); };
  }, [cal]);
  const [all, setAll] = useState(false);    // 전체 보기 (처음에는 유사도 상위 10종목)
  const [picked, setPicked] = useState<PortfolioStock | null>(null);   // 누른 종목 → 종목 상세 시트

  useEffect(() => {
    let live = true;
    setRes(null);
    setFailed(false);
    api.changes(view.key)
      .then((r) => {
        if (!live) return;
        setRes(r);
        setDay(0);
      })
      .catch(() => live && setFailed(true));
    return () => { live = false; };
  }, [view.key]);

  const changes = res?.changes ?? [];
  // 오늘(가장 최근 스냅샷) 새로 들어온 종목 → NEW
  const fresh = new Set(changes[0] && changes[0].date === res?.asof ? changes[0].added.map((x) => x.code) : []);
  const cur = changes[Math.min(day, changes.length - 1)];
  const TOP = 10;
  const list = all ? view.portfolio : view.portfolio.slice(0, TOP);

  return (
    <section className="screen detail">
      <TopBar onBack={onBack}
              title={<>종목 구성 <Help text={`${asof ? `${asof} 기준, ` : ""}최근 20거래일 차트가 ${view.character} 모양과 닮은 코스피200 종목을 모두 보여 줘요. 유사도 80 이상이면 들어오고 75 이하로 떨어지면 빠져요. 종목을 누르면 1년 종가를 볼 수 있어요.`} /></>} />
      <div className="title-row"><b>전체</b><small>유사도순</small></div>
      <div className="list-card stock-list">
        {list.map((p) => (
          <button className="srow" key={p.code} onClick={() => setPicked(p)}>
            <span className="rk">{p.rank}</span>
            <StockLogo name={p.name} code={p.code} size={40} />
            <span className="who">
              <b><span>{p.name}</span>{fresh.has(p.code) && <em className="new-badge">NEW</em>}</b>
              <small>KOSPI · {p.code}</small>
            </span>
            <span className="val">{Number.isFinite(p.score) ? `${p.score.toFixed(1)}%` : "-"}</span>
          </button>
        ))}
        <FewStocks character={view.character} n={view.portfolio.length} />
        {view.portfolio.length > TOP && (
          <button className="btn" onClick={() => setAll(!all)}>{all ? "접기" : `전체 보기 (${view.portfolio.length}종목)`}</button>
        )}
      </div>

      <h3 className="chg-title">종목 구성 변경 내역</h3>
      <div className="card chg">
        {failed ? (
          <p className="mp-empty">변경 내역을 불러오지 못했어요</p>
        ) : !res ? (
          <p className="mp-empty">변경 내역을 불러오고 있어요</p>
        ) : !cur ? (
          <p className="mp-empty">아직 바뀐 적이 없어요. 매일 장 마감 뒤 전날과 비교해 쌓여요</p>
        ) : (
          <>
            {/* ‹ 날짜 ▾ › : 종목 구성이 바뀐 날만 하루씩 넘긴다. 날짜를 누르면 달력에서 바로 고를 수 있다 */}
            <div className={`chg-nav ${cal ? "open" : ""}`}>
              <button className="prev" onClick={() => setDay(day + 1)} disabled={day >= changes.length - 1} aria-label="이전 날"><Chevron /></button>
              <span className="chg-date" ref={calRef}>
                <button className="chg-pick" onClick={() => setCal(!cal)} aria-haspopup="dialog" aria-expanded={cal}>
                  <b>{cur.date.replaceAll("-", ".")}</b>
                  <i aria-hidden />
                </button>
                {cal && (
                  <Calendar days={changes.map((c) => c.date)} value={cur.date}
                            onPick={(d) => { setDay(changes.findIndex((c) => c.date === d)); setCal(false); }} />
                )}
              </span>
              <button onClick={() => setDay(day - 1)} disabled={day <= 0} aria-label="다음 날"><Chevron /></button>
            </div>
            <ul>
              {cur.added.map((x) => <li key={`+${x.code}`} className="in"><i aria-label="편입" role="img" />{x.name}</li>)}
              {cur.removed.map((x) => <li key={`-${x.code}`} className="out"><i aria-label="제외" role="img" />{x.name}</li>)}
            </ul>
          </>
        )}
      </div>
      <Note />
      {picked && <StockSheet stock={picked} onClose={() => setPicked(null)} />}
    </section>
  );
}

// 변경 내역 날짜 달력: 종목 구성이 바뀐 날만 누를 수 있다 (나머지 날은 흐리게). 달은 내역이 있는 범위 안에서만 넘긴다.
function Calendar({ days, value, onPick }: { days: string[]; value: string; onPick: (d: string) => void }) {
  const [ym, setYm] = useState(value.slice(0, 7));
  const has = new Set(days);
  const months = [...new Set(days.map((d) => d.slice(0, 7)))].sort();
  const [y, m] = ym.split("-").map(Number);
  const first = new Date(y, m - 1, 1).getDay();            // 1일의 요일 (0 = 일)
  const count = new Date(y, m, 0).getDate();
  const move = (d: number) => {
    const t = new Date(y, m - 1 + d, 1);
    setYm(`${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}`);
  };
  const cells: (number | null)[] = [...Array(first).fill(null), ...Array.from({ length: count }, (_, i) => i + 1)];
  while (cells.length < 42) cells.push(null);              // 항상 6줄: 달이 바뀌어도 달력 높이가 같게
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, []);
  return (
    <div className="cal" role="dialog" aria-label="날짜 고르기" ref={box}>
      <div className="cal-hd">
        <button className="prev" onClick={() => move(-1)} disabled={ym <= months[0]} aria-label="이전 달"><Chevron /></button>
        <b>{y}년 {m}월</b>
        <button onClick={() => move(1)} disabled={ym >= months[months.length - 1]} aria-label="다음 달"><Chevron /></button>
      </div>
      <div className="cal-grid">
        {["일", "월", "화", "수", "목", "금", "토"].map((w) => <span key={w} className="wk">{w}</span>)}
        {cells.map((d, i) => {
          if (d == null) return <span key={`e${i}`} className="blank" />;
          const iso = `${ym}-${String(d).padStart(2, "0")}`;
          return (
            <button key={iso} disabled={!has.has(iso)} className={iso === value ? "on" : has.has(iso) ? "has" : ""}
                    aria-pressed={iso === value} onClick={() => onPick(iso)}>{d}</button>
          );
        })}
      </div>
      <p>색이 있는 날에 종목 구성이 바뀌었어요</p>
    </div>
  );
}

// Figma '종목 구성 · 종목 상세 시트': 종목 · 종가 · 전일 대비 · 1년 종가 추이 · 매수하기 / 닫기
function StockSheet({ stock, onClose }: { stock: PortfolioStock; onClose: () => void }) {
  const [d, setD] = useState<StockDetail | null>(null);
  const [failed, setFailed] = useState(false);
  const [buyNote, setBuyNote] = useState(false);
  useEffect(() => {
    let live = true;
    api.stock(stock.code).then((r) => live && setD(r)).catch(() => live && setFailed(true));
    return () => { live = false; };
  }, [stock.code]);
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", esc);
    };
  }, [onClose]);

  const close = d?.close ?? stock.close;
  const dir = d ? (d.change > 0 ? "up" : d.change < 0 ? "down" : "") : "";
  return (
    <div className="sheet-dim" onClick={onClose}>
      <div className="sheet stock-sheet" role="dialog" aria-modal="true" aria-label={`${stock.name} 종목 상세`} onClick={(e) => e.stopPropagation()}>
        <i className="grip" aria-hidden />
        <div className="ss-head">
          <StockLogo name={stock.name} code={stock.code} size={34} />
          <div><b>{stock.name}</b><small>KOSPI · {stock.code}</small></div>
        </div>
        <hr className="divider" />
        <div className="ss-price">
          <b>{won(close)}</b>
          {d && (
            <span className={dir}>
              {d.change > 0 ? "▲" : d.change < 0 ? "▼" : "–"} {won(Math.abs(d.change))} ({d.pct > 0 ? "+" : d.pct < 0 ? "−" : ""}{Math.abs(d.pct).toFixed(2)}%)
            </span>
          )}
        </div>
        <div className="ss-chart">
          <div className="ss-chart-hd"><b>종가 추이</b><small>1년</small></div>
          {d ? <YearChart d={d} /> : <p className="mp-empty">{failed ? "시세를 불러오지 못했어요" : "시세를 불러오고 있어요"}</p>}
        </div>
        {buyNote && <p className="ss-note" role="status">매수 주문은 아직 연결되지 않았어요</p>}
        <div className="ss-btns">
          <button className="btn buy" onClick={() => setBuyNote(true)}>매수하기</button>
          <button className="btn ghost" onClick={onClose}>닫기</button>
        </div>
      </div>
    </div>
  );
}

// 1년 일별 종가: 왼쪽 가격 눈금 · 파란 선과 옅은 면 · 마지막 점 · 아래 시작/끝 날짜
function YearChart({ d }: { d: StockDetail }) {
  const W = 384, H = 178, L = 47, R = 377, T = 12, B = 168;
  const v = d.closes;
  const lo = Math.min(...v), hi = Math.max(...v);
  const raw = (hi - lo || hi || 1) / 5;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * pow).find((s) => s >= raw) ?? raw;
  const y0 = Math.floor(lo / step) * step, y1 = Math.ceil(hi / step) * step || y0 + step;
  const ticks: number[] = [];
  for (let t = y0 + step; t <= y1 + 1e-9; t += step) ticks.push(t);
  const X = (i: number) => L + ((R - L) * i) / Math.max(1, v.length - 1);
  const Y = (p: number) => B - ((p - y0) / (y1 - y0 || 1)) * (B - T);
  const pts = v.map((p, i) => `${X(i).toFixed(1)},${Y(p).toFixed(1)}`).join(" ");
  const last = v.length - 1;
  return (
    <>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`${d.name} 최근 1년 종가`}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={R} y1={Y(t)} y2={Y(t)} stroke="#e5e2db" />
            <text x={41} y={Y(t) + 4} textAnchor="end" className="axis" style={{ fontSize: 11 }}>{Math.round(t).toLocaleString("ko-KR")}</text>
          </g>
        ))}
        <polygon points={`${L},${B} ${pts} ${R},${B}`} fill="rgba(49,130,246,.12)" />
        <polyline points={pts} fill="none" stroke="#3182f6" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={X(last)} cy={Y(v[last])} r="3" fill="#3182f6" />
      </svg>
      <div className="axis-row ss-dates"><span>{d.dates[0].replaceAll("-", ".")}</span><span>{d.dates[last].replaceAll("-", ".")}</span></div>
    </>
  );
}
