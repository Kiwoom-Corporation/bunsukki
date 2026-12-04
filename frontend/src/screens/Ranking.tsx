import { useRef, useState } from "react";
import { Avatar } from "../components/bits";
import { hero, USER_NAME } from "../heroes";
import { pct, upDown } from "../format";
import type { Account, RankingRow } from "../types";

// Figma 최종 · 순위/홈 (회색 배경 버전). 연결한 계좌마다 '내 영웅' 카드가 한 장씩.
export default function Ranking({ accounts, ranking, asof, onOpen, onPick, onAdd }: {
  accounts: Account[];
  ranking: RankingRow[];
  asof: string;
  onOpen: (id: string) => void; // 내 영웅 카드 → 그 계좌의 영웅 확인
  onPick: (key: string) => void; // 전체 순위의 캐릭터 → 그 캐릭터 카드
  onAdd: () => void;
}) {
  const [page, setPage] = useState(0);
  const strip = useRef<HTMLDivElement>(null);
  const mine = new Set(accounts.map((a) => a.result.hero.type.character));

  return (
    <section className="screen ranking">
      <div className="rk-head">
        <h1>영웅 순위</h1>
        <button className="round-btn" onClick={onAdd} aria-label="계좌 추가">
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden>
            <path d="M12 5v14M5 12h14" stroke="#191f28" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
      </div>

      <div className="title-row"><b>내 영웅의 수익률</b><small>{accounts.length ? page + 1 : 0} / {accounts.length}</small></div>
      <div className="my-strip" ref={strip}
           onScroll={() => strip.current && setPage(Math.round(strip.current.scrollLeft / strip.current.clientWidth))}>
        {accounts.map((a) => {
          const t = a.result.hero.type;
          const r = ranking.find((x) => x.key === t.key);
          const acc = a.result.account;
          return (
            <button className="my-card" key={a.id} onClick={() => onOpen(a.id)}>
              <div className="a"><span>{acc.broker} · {acc.label}</span><span>{acc.masked ? `•••• ${acc.masked}` : USER_NAME}</span></div>
              <div className="m">
                <Avatar character={t.character} size={56} />
                <div><b>{t.character}</b><small>20거래일 수익률</small></div>
                <span className={`v ${upDown(r?.ret)}`}>{pct(r?.ret)}</span>
              </div>
              <div className="f">전체 영웅 {ranking.length} 명 중 <b>{r?.rank ?? "-"} 위</b></div>
            </button>
          );
        })}
      </div>
      <div className="dots">
        {accounts.map((_, i) => <i key={i} className={i === page ? "on" : ""} />)}
      </div>

      <div className="title-row"><b>전체 영웅 순위</b><small>20거래일 수익률 순 · {asof.slice(5).replace("-", ".")} 기준</small></div>
      <div className="list-card">
        {ranking.map((r) => (
          <button className="lr" key={r.key} onClick={() => onPick(r.key)}>
            <span className={`n ${r.rank <= 3 ? "best" : ""}`}>{r.rank}</span>
            <Avatar character={r.character} />
            <div>
              <b>{r.character}</b>
              {mine.has(r.character) && <span className="badge">내 영웅</span>}
              <small>{hero(r.character).instinct || r.name}</small>
            </div>
            <span className={`v ${upDown(r.ret)}`}>{pct(r.ret)}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
