import { useEffect, useState } from "react";
import { Avatar, BrokerLogo, Chevron, HomeHeader, StarIcon } from "../components/bits";
import { ShapeLine, shapeLabel } from "../shapes";
import type { Account, RankingRow } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 마이페이지: 계좌 관리 · 지난 분석 리포트 · 즐겨찾기한 영웅 (+ 영웅 추가하기 시트)
export default function MyPage({ accounts, heroes, favs, unread, onOpen, onPick, onFav, onAdd, onAlarm, onTab, onAccounts, onReports }: {
  accounts: Account[];
  heroes: RankingRow[]; // 영웅 9명 (형 key · 이름 · 캐릭터)
  favs: string[];
  unread: number;
  onOpen: (id: string) => void; // 리포트 → 그 계좌의 분석 리포트 (경향 → 영웅 확인)
  onPick: (key: string) => void; // 즐겨찾기 카드 → 그 캐릭터
  onFav: (key: string) => void;
  onAdd: () => void; // 계좌 추가 → 계좌 선택
  onAccounts: () => void; // 계좌 관리 전체 보기
  onReports: () => void; // 지난 분석 리포트 전체 보기
  onAlarm: () => void;
  onTab: (t: "home" | "my") => void;
}) {
  const [sheet, setSheet] = useState(false);
  const reports = [...accounts].sort((a, b) => b.result.asof.localeCompare(a.result.asof));
  const shown = reports.slice(0, 3);
  // 즐겨찾기한 영웅은 가나다순
  const favHeroes = favs.map((k) => heroes.find((h) => h.key === k)).filter((h): h is RankingRow => !!h)
    .sort((a, b) => a.character.localeCompare(b.character, "ko"));
  // 계좌 관리: 키움증권 계좌가 항상 맨 앞
  const ordered = [...accounts].sort((a, b) =>
    Number(b.result.account.broker.includes("키움")) - Number(a.result.account.broker.includes("키움")));

  return (
    <section className="screen ranking mypage">
      <HomeHeader tab="my" onTab={onTab} onAlarm={onAlarm} unread={unread} />

      <div className="sec">
        <h3 className="sec-title">계좌 관리</h3>
        <div className="card">
          <div className="mp-hd">
            <span>연결된 계좌 {accounts.length}개</span>
            <button className="more" onClick={accounts.length ? onAccounts : onAdd}>{accounts.length ? "전체 보기" : "계좌 추가"} <Chevron /></button>
          </div>
          {accounts.length > 0 ? (
            <div className="brokers">
              {ordered.map((a) => (
                <BrokerLogo key={a.id} broker={a.result.account.broker} />
              ))}
            </div>
          ) : (
            <p className="mp-empty">아직 연결한 계좌가 없어요</p>
          )}
        </div>
      </div>

      <div className="sec">
        <h3 className="sec-title">지난 분석 리포트</h3>
        <div className="card">
          <div className="mp-hd">
            <span>리포트 {reports.length}개</span>
            {reports.length > 0 && <button className="more" onClick={onReports}>전체 보기 <Chevron /></button>}
          </div>
          {shown.map((a) => {
            const t = a.result.hero.type;
            const acc = a.result.account;
            return (
              <button key={a.id} className="rp" onClick={() => onOpen(a.id)}>
                <BrokerLogo broker={acc.broker} />
                <span className="tx">
                  <b>{acc.broker} · {acc.label}{acc.masked ? `(${acc.masked})` : ""}</b>
                  <small>{a.result.asof.replaceAll("-", ".")} · {t.character}</small>
                </span>
                <span className="chev" aria-hidden><Chevron /></span>
              </button>
            );
          })}
          {!reports.length && <p className="mp-empty">아직 분석한 계좌가 없어요</p>}
        </div>
      </div>

      <div className="sec">
        <h3 className="sec-title">즐겨찾기한 영웅 <span className="cnt">{favHeroes.length}</span></h3>
        <div className="card">
          {favHeroes.length > 0 ? (
            <div className="hero-grid">
              {favHeroes.map((h) => (
                <HeroTile key={h.key} h={h} on onClick={() => onPick(h.key)} onStar={() => onFav(h.key)} />
              ))}
            </div>
          ) : (
            <p className="mp-empty">별을 눌러 관심 있는 영웅을 모아 보세요</p>
          )}
          <button className="btn" onClick={() => setSheet(true)}>
            <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden>
              <path d="M9 3v12M3 9h12" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
            영웅 추가하기
          </button>
        </div>
      </div>

      {sheet && <AddSheet heroes={heroes} favs={favs} onFav={onFav} onClose={() => setSheet(false)} />}
    </section>
  );
}

// 영웅 카드: 캐릭터 · 모양 이름 · 별 · 대표 모양 선. 즐겨찾기면 분홍 테두리.
function HeroTile({ h, on, onClick, onStar }: { h: RankingRow; on: boolean; onClick: () => void; onStar: () => void }) {
  return (
    <div className={`hero-tile ${on ? "on" : ""}`} role="button" tabIndex={0} onClick={onClick}
         onKeyDown={(e) => { if (e.key === "Enter") onClick(); }}>
      <button className="star-btn" aria-pressed={on} aria-label={`${h.character} 즐겨찾기`}
              onClick={(e) => { e.stopPropagation(); onStar(); }}>
        <StarIcon on={on} />
      </button>
      <span className="who"><Avatar character={h.character} size={24} /><b>{h.character}</b></span>
      <small>{shapeLabel(h.name)}</small>
      <ShapeLine shapeKey={h.key} width={160} height={46} strokeWidth={2} />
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
