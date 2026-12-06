import { useEffect, useState } from "react";
import { Avatar, HomeHeader, StarIcon } from "../components/bits";
import { ShapeLine, shapeLabel } from "../shapes";
import type { Account, RankingRow } from "../types";

// 마이페이지: 지난 분석 리포트 · 즐겨찾기한 영웅 (+ 영웅 추가하기 시트)
export default function MyPage({ accounts, heroes, favs, unread, onOpen, onPick, onFav, onAlarm, onTab }: {
  accounts: Account[];
  heroes: RankingRow[]; // 영웅 10명 (형 key · 이름 · 캐릭터)
  favs: string[];
  unread: number;
  onOpen: (id: string) => void; // 리포트 → 그 계좌의 영웅 확인
  onPick: (key: string) => void; // 즐겨찾기 카드 → 그 캐릭터
  onFav: (key: string) => void;
  onAlarm: () => void;
  onTab: (t: "home" | "my") => void;
}) {
  const [all, setAll] = useState(false);
  const [sheet, setSheet] = useState(false);
  const reports = [...accounts].sort((a, b) => b.result.asof.localeCompare(a.result.asof));
  const shown = all ? reports : reports.slice(0, 3);
  const favHeroes = favs.map((k) => heroes.find((h) => h.key === k)).filter((h): h is RankingRow => !!h);

  return (
    <section className="screen ranking mypage">
      <HomeHeader tab="my" onTab={onTab} onAlarm={onAlarm} unread={unread} />

      <div className="mp-card">
        <div className="mp-hd">
          <b>지난 분석 리포트</b>
          {reports.length > 3 && (
            <button className="more" onClick={() => setAll(!all)}>{all ? "접기" : "전체 보기"} ›</button>
          )}
        </div>
        {shown.map((a, i) => {
          const t = a.result.hero.type;
          const acc = a.result.account;
          return (
            <button key={a.id} className="rp" onClick={() => onOpen(a.id)}>
              <Avatar character={t.character} size={40} />
              <span className="tx">
                <b>{t.character}형{i === 0 && <em>최신</em>}</b>
                <small>{a.result.asof.replaceAll("-", ".")} · {acc.broker} · {acc.label}{acc.masked ? `(${acc.masked})` : ""}</small>
              </span>
              <span className="chev" aria-hidden>›</span>
            </button>
          );
        })}
        {!reports.length && <p className="mp-empty">아직 분석한 계좌가 없어요</p>}
      </div>

      <div className="mp-card">
        <div className="mp-hd"><b>즐겨찾기한 영웅 <span className="cnt">{favHeroes.length}</span></b></div>
        {favHeroes.length > 0 ? (
          <div className="hero-grid">
            {favHeroes.map((h) => (
              <HeroTile key={h.key} h={h} on onClick={() => onPick(h.key)} onStar={() => onFav(h.key)} />
            ))}
          </div>
        ) : (
          <p className="mp-empty">별을 눌러 관심 있는 영웅을 모아 보세요</p>
        )}
        <button className="add-hero" onClick={() => setSheet(true)}>＋ 영웅 추가하기</button>
      </div>

      {sheet && <AddSheet heroes={heroes} favs={favs} onFav={onFav} onClose={() => setSheet(false)} />}
    </section>
  );
}

// 영웅 카드: 대표 모양 선 · 별 · 캐릭터 · 모양 이름. 즐겨찾기면 파란 테두리.
function HeroTile({ h, on, onClick, onStar }: { h: RankingRow; on: boolean; onClick: () => void; onStar: () => void }) {
  return (
    <div className={`hero-tile ${on ? "on" : ""}`} role="button" tabIndex={0} onClick={onClick}
         onKeyDown={(e) => { if (e.key === "Enter") onClick(); }}>
      <button className="star-btn" aria-pressed={on} aria-label={`${h.character} 즐겨찾기`}
              onClick={(e) => { e.stopPropagation(); onStar(); }}>
        <StarIcon on={on} />
      </button>
      <ShapeLine shapeKey={h.key} width={160} height={52} strokeWidth={2} />
      <span className="who"><Avatar character={h.character} size={24} /><b>{h.character}형</b></span>
      <small>{shapeLabel(h.name)}</small>
    </div>
  );
}

// 아래에서 올라오는 '영웅 추가하기' 시트: 카드를 누르면 즐겨찾기에 넣거나 뺀다
function AddSheet({ heroes, favs, onFav, onClose }: {
  heroes: RankingRow[]; favs: string[]; onFav: (key: string) => void; onClose: () => void;
}) {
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
  // 시트를 여는 동안 순서가 흔들리지 않게, 연 순간의 즐겨찾기 순서로 고정 (즐겨찾기 안 한 영웅 먼저)
  const [order] = useState(() =>
    [...heroes].sort((a, b) => Number(favs.includes(a.key)) - Number(favs.includes(b.key))));

  return (
    <div className="sheet-dim" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label="영웅 추가하기" onClick={(e) => e.stopPropagation()}>
        <i className="grip" aria-hidden />
        <div className="sheet-hd">
          <div>
            <b>영웅 추가하기</b>
            <small>영웅 카드를 눌러 즐겨찾기에 추가하거나 뺄 수 있어요</small>
          </div>
          <button className="x" onClick={onClose} aria-label="닫기">✕</button>
        </div>
        <div className="sheet-body">
          <div className="hero-grid">
            {order.map((h) => (
              <HeroTile key={h.key} h={h} on={favs.includes(h.key)} onClick={() => onFav(h.key)} onStar={() => onFav(h.key)} />
            ))}
          </div>
        </div>
        <div className="sheet-ft"><button className="btn" onClick={onClose}>완료</button></div>
      </div>
    </div>
  );
}
