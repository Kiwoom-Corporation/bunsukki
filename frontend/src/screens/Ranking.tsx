import { useRef, useState } from "react";
import { Avatar, Help, HomeHeader, Note, StarIcon } from "../components/bits";
import { hero, USER_NAME } from "../heroes";
import { pct, upDown } from "../format";
import type { Account, RankingRow } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 순위/홈. 연결한 계좌마다 '내 영웅' 카드가 한 장씩, 맨 끝에 계좌 추가 카드.
//   위쪽: 홈 / 마이페이지 탭 · 오른쪽 알림(종) 버튼. 순위의 별 = 즐겨찾기 (누르면 추가·해제)
export default function Ranking({ accounts, ranking, asof, favs, unread, onOpen, onPick, onAdd, onAlarm, onTab, onFav }: {
  accounts: Account[];
  ranking: RankingRow[];
  asof: string;
  favs: string[]; // 즐겨찾기한 형 key
  unread: number; // 안 읽은 알림 수
  onOpen: (id: string) => void; // 내 영웅 카드 → 그 계좌의 영웅 확인
  onPick: (key: string) => void; // 전체 순위의 캐릭터 → 그 캐릭터 카드
  onAdd: () => void;
  onAlarm: () => void;
  onTab: (t: "home" | "my") => void;
  onFav: (key: string) => void;
}) {
  const [page, setPage] = useState(0);
  const strip = useRef<HTMLDivElement>(null);

  return (
    <section className="screen ranking">
      <HomeHeader tab="home" onTab={onTab} onAlarm={onAlarm} unread={unread} />

      <div className="title-row"><b>내 영웅</b><small>{accounts.length ? page + 1 : 0} / {accounts.length}</small></div>
      <div className="my-strip" ref={strip}
           onScroll={() => strip.current && setPage(Math.min(accounts.length - 1, Math.round(strip.current.scrollLeft / strip.current.clientWidth)))}>
        {accounts.map((a) => {
          const t = a.result.hero.type;
          const r = ranking.find((x) => x.key === t.key);
          const acc = a.result.account;
          return (
            <button className="my-card" key={a.id} onClick={() => onOpen(a.id)}>
              <div className="a">{acc.broker} · {acc.label}{acc.masked ? `(${acc.masked})` : ` · ${USER_NAME}`}</div>
              <div className="m">
                <Avatar character={t.character} size={56} face />
                <div><b>{t.character}</b><small>{hero(t.character).instinct || t.name}</small></div>
                <span className={`v ${upDown(r?.ret)}`}>{pct(r?.ret)}</span>
              </div>
              <div className="f">{r?.rank != null ? <>전체 영웅 {ranking.length} 명 중 <b>{r.rank} 위</b></> : <b>순위 없음</b>}</div>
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

      <div className="title-row">
        <b>전체 영웅 순위 <Help text="각 영웅 모양이던 종목을 20거래일 전에 같은 비중으로 샀을 때의 수익률 순위예요" /></b>
        <small>{asof.slice(5).replace("-", ".")} 기준</small>
      </div>
      <div className="list-card">
        {ranking.map((r) => {
          const on = favs.includes(r.key);
          return (
            <div className={`lr ${r.rank != null && r.rank <= 3 ? "top" : ""}`} key={r.key} role="button" tabIndex={0} onClick={() => onPick(r.key)}
                 onKeyDown={(e) => { if (e.key === "Enter") onPick(r.key); }}>
              <span className="n">{r.rank ?? "–"}</span>
              <Avatar character={r.character} face />
              <div>
                <b>
                  {r.character}
                  <button className="star-btn" aria-pressed={on} aria-label={`${r.character} 즐겨찾기`}
                          onClick={(e) => { e.stopPropagation(); onFav(r.key); }}>
                    <StarIcon on={on} size={16} />
                  </button>
                </b>
                <small>{hero(r.character).instinct || r.name}</small>
              </div>
              <span className={`v ${upDown(r.ret)}`}>{r.rank != null ? pct(r.ret) : "순위 없음"}</span>
            </div>
          );
        })}
      </div>
      <Note />
    </section>
  );
}
