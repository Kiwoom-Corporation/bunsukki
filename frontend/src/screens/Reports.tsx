import { useState } from "react";
import { BrokerLogo, Chevron, TopBar } from "../components/bits";
import type { Account } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 지난 분석 리포트 (마이페이지 → 지난 분석 리포트 '전체 보기')
//   최신순(달마다 묶음) / 계좌별(계좌마다 묶음). 리포트를 누르면 그 계좌의 경향 → 영웅 확인.
//   지금은 계좌마다 가장 최근 분석 한 건만 저장하므로, 리포트 수 = 연결한 계좌 수.
export default function Reports({ accounts, onBack, onOpen }: {
  accounts: Account[];
  onBack: () => void;
  onOpen: (id: string) => void;
}) {
  const [by, setBy] = useState<"date" | "account">("date");
  const reports = [...accounts].sort((a, b) => b.result.asof.localeCompare(a.result.asof));
  const title = (a: Account) => {
    const c = a.result.account;
    return `${c.broker} · ${c.label}${c.masked ? `(${c.masked})` : ""}`;
  };
  // 계좌마다 가장 최근 리포트에 '최신'
  const latest = new Set<string>();
  const seen = new Set<string>();
  reports.forEach((a) => { if (!seen.has(title(a))) { seen.add(title(a)); latest.add(a.id); } });

  const row = (a: Account) => (
    <button key={a.id} className="rp" onClick={() => onOpen(a.id)}>
      <BrokerLogo broker={a.result.account.broker} size={44} />
      <span className="tx">
        <b>{title(a)}{latest.has(a.id) && <em className="tag">최신</em>}</b>
        <small>{a.result.asof.replaceAll("-", ".")} · {a.result.hero.type.character}</small>
      </span>
      <span className="chev" aria-hidden><Chevron /></span>
    </button>
  );

  const months = [...new Set(reports.map((a) => a.result.asof.slice(0, 7)))];
  const groups = [...new Set(reports.map(title))];

  return (
    <section className="screen detail">
      <TopBar title="지난 분석 리포트" onBack={onBack} />
      <div className="rp-bar">
        <span>리포트 {reports.length}개</span>
        <div className="seg" role="tablist">
          <button role="tab" aria-selected={by === "date"} className={by === "date" ? "on" : ""} onClick={() => setBy("date")}>최신순</button>
          <button role="tab" aria-selected={by === "account"} className={by === "account" ? "on" : ""} onClick={() => setBy("account")}>계좌별</button>
        </div>
      </div>
      {!reports.length && <div className="card"><p className="mp-empty">아직 분석한 계좌가 없어요</p></div>}
      {by === "date" && reports.length > 0 && (
        <div className="card rp-list">
          {months.map((m) => (
            <div key={m} className="rp-group">
              <h4>{m.slice(0, 4)}년 {Number(m.slice(5))}월</h4>
              {reports.filter((a) => a.result.asof.startsWith(m)).map(row)}
            </div>
          ))}
        </div>
      )}
      {by === "account" && groups.map((g) => {
        const xs = reports.filter((a) => title(a) === g);
        const c = xs[0].result.account;
        return (
          <div key={g} className="card rp-list">
            <div className="rp-acct"><b>{c.broker}</b><span>{c.label}{c.masked ? `(${c.masked})` : ""}</span><small>리포트 {xs.length}개</small></div>
            {xs.map(row)}
          </div>
        );
      })}
      <p className="foot-note">리포트는 계좌마다 가장 최근 분석 한 건을 보관합니다.<br />다시 분석하면 새 결과로 바뀝니다.</p>
    </section>
  );
}
