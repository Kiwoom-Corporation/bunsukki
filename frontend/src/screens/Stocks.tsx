import { useEffect, useState } from "react";
import { api } from "../api";
import { Chevron, FewStocks, Help, Note, StockLogo, TopBar } from "../components/bits";
import type { ChangesResponse, HeroView } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 영웅 상세 · 종목 구성 (영웅 상세 → '전체 보기')
//   전체: 지금 차트가 이 영웅 모양과 닮은 종목을 유사도순으로 (서버가 주는 TOP 10)
//   종목 구성 변경 내역: 매일 스냅샷의 TOP 10 을 전날과 비교해 편입(+)·제외(−)를 달마다 보여 준다
export default function Stocks({ view, onBack }: { view: HeroView; onBack: () => void }) {
  const asof = view.portfolio[0]?.dates.slice(-1)[0] ?? "";
  const [res, setRes] = useState<ChangesResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [month, setMonth] = useState("");   // YYYY-MM

  useEffect(() => {
    let live = true;
    setRes(null);
    setFailed(false);
    api.changes(view.key)
      .then((r) => {
        if (!live) return;
        setRes(r);
        setMonth((r.changes[0]?.date ?? r.asof ?? "").slice(0, 7));
      })
      .catch(() => live && setFailed(true));
    return () => { live = false; };
  }, [view.key]);

  const changes = res?.changes ?? [];
  // 오늘(가장 최근 스냅샷) 새로 들어온 종목 → NEW
  const fresh = new Set(changes[0] && changes[0].date === res?.asof ? changes[0].added.map((x) => x.code) : []);
  const newest = (res?.asof ?? changes[0]?.date ?? "").slice(0, 7);
  const oldest = (changes[changes.length - 1]?.date ?? newest).slice(0, 7);
  const shift = (d: number) => {
    const [y, m] = month.split("-").map(Number);
    const t = new Date(y, m - 1 + d, 1);
    setMonth(`${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}`);
  };
  const shown = changes.filter((c) => c.date.startsWith(month));

  return (
    <section className="screen detail">
      <TopBar onBack={onBack}
              title={<>종목 구성 <Help text={`${asof ? `${asof} 기준, ` : ""}최근 20거래일 차트가 ${view.character} 모양과 닮은 코스피200 종목이에요. 유사도가 높을수록 모양이 가까워요.`} /></>} />
      <div className="title-row"><b>전체</b><small>유사도순</small></div>
      <div className="list-card stock-list">
        {view.portfolio.map((p) => (
          <div className="srow" key={p.code}>
            <span className="rk">{p.rank}</span>
            <StockLogo name={p.name} code={p.code} size={40} />
            <span className="who">
              <b><span>{p.name}</span>{fresh.has(p.code) && <em className="new-badge">NEW</em>}</b>
              <small>KOSPI · {p.code}</small>
            </span>
            <span className="val">{Number.isFinite(p.score) ? `${p.score.toFixed(1)}%` : "-"}</span>
          </div>
        ))}
        <FewStocks character={view.character} n={view.portfolio.length} />
      </div>

      <h3 className="chg-title">종목 구성 변경 내역</h3>
      <div className="card chg">
        {failed ? (
          <p className="mp-empty">변경 내역을 불러오지 못했어요</p>
        ) : !res ? (
          <p className="mp-empty">변경 내역을 불러오고 있어요</p>
        ) : !month ? (
          <p className="mp-empty">아직 변경 내역이 없어요</p>
        ) : (
          <>
            <div className="chg-nav">
              <button className="prev" onClick={() => shift(-1)} disabled={month <= oldest} aria-label="이전 달"><Chevron /></button>
              <b>{Number(month.slice(5))}월</b>
              <button onClick={() => shift(1)} disabled={month >= newest} aria-label="다음 달"><Chevron /></button>
            </div>
            {shown.length === 0 && (
              <p className="mp-empty">
                {changes.length ? "이 달에는 종목 구성이 바뀌지 않았어요" : "아직 바뀐 적이 없어요. 매일 장 마감 뒤 전날과 비교해 쌓여요"}
              </p>
            )}
            {shown.map((c) => (
              <div key={c.date} className="chg">
                <time dateTime={c.date}>{c.date.replaceAll("-", ".")}</time>
                <ul>
                  {c.added.map((x) => <li key={`+${x.code}`} className="in"><i aria-label="편입" role="img" />{x.name}</li>)}
                  {c.removed.map((x) => <li key={`-${x.code}`} className="out"><i aria-label="제외" role="img" />{x.name}</li>)}
                </ul>
              </div>
            ))}
          </>
        )}
      </div>
      <Note />
    </section>
  );
}
