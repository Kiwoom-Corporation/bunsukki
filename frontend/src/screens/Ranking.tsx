import { useRef, useState } from "react";
import { Avatar } from "../components/bits";
import { hero, USER_NAME } from "../heroes";
import { pct, upDown } from "../format";
import type { Account, RankingRow } from "../types";

// Figma 최종 · 순위/홈 (회색 배경 버전). 연결한 계좌마다 '내 영웅' 카드가 한 장씩, 맨 끝에 계좌 추가 카드.
//   위쪽: 홈 / 마이페이지 탭 · 오른쪽 알림(종) 버튼
export default function Ranking({ accounts, ranking, asof, onOpen, onPick, onAdd, onAlarm, onMyPage }: {
  accounts: Account[];
  ranking: RankingRow[];
  asof: string;
  onOpen: (id: string) => void; // 내 영웅 카드 → 그 계좌의 영웅 확인
  onPick: (key: string) => void; // 전체 순위의 캐릭터 → 그 캐릭터 카드
  onAdd: () => void;
  onAlarm?: () => void; // 알림 (아직 화면 없음)
  onMyPage?: () => void; // 마이페이지 (아직 화면 없음)
}) {
  const [page, setPage] = useState(0);
  const strip = useRef<HTMLDivElement>(null);
  const mine = new Set(accounts.map((a) => a.result.hero.type.character));

  return (
    <section className="screen ranking">
      <div className="rk-head">
        <nav className="rk-tabs">
          <h1 className="on">홈</h1>
          <button onClick={onMyPage}>마이페이지</button>
        </nav>
        <button className="round-btn" onClick={onAlarm} aria-label="알림">
          <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden fill="none" stroke="#191f28" strokeWidth="1.8"
               strokeLinecap="round" strokeLinejoin="round">
            <path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z" />
            <path d="M10 20.5a2 2 0 0 0 4 0" />
          </svg>
        </button>
      </div>

      <div className="title-row"><b>내 영웅의 수익률</b><small>{accounts.length ? page + 1 : 0} / {accounts.length}</small></div>
      <div className="my-strip" ref={strip}
           onScroll={() => strip.current && setPage(Math.min(accounts.length - 1, Math.round(strip.current.scrollLeft / strip.current.clientWidth)))}>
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
        <button className="my-card add" onClick={onAdd}>
          <span className="plus" aria-hidden>+</span>
          다른 계좌 연결하기
        </button>
      </div>
      <div className="dots">
        {accounts.map((_, i) => <i key={i} className={i === page ? "on" : ""} />)}
      </div>

      <div className="title-row"><b>전체 영웅 순위</b><small>20거래일 수익률 순 · {asof.slice(5).replace("-", ".")} 기준</small></div>
      <div className="list-card">
        {ranking.map((r) => (
          <button className="lr" key={r.key} onClick={() => onPick(r.key)}>
            <span className="n">{r.rank}</span>
            <Avatar character={r.character} />
            <div>
              <b>
                {r.character}
                <Star on={mine.has(r.character)} />
              </b>
              <small>{hero(r.character).instinct || r.name}</small>
            </div>
            <span className={`v ${upDown(r.ret)}`}>{pct(r.ret)}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

// 이름 옆 별: 내 영웅이면 노란 별, 아니면 빈 별
function Star({ on }: { on: boolean }) {
  return (
    <svg className={`star ${on ? "on" : ""}`} viewBox="0 0 24 24" role="img" aria-label={on ? "내 영웅" : undefined}
         aria-hidden={on ? undefined : true}>
      <path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" />
    </svg>
  );
}
