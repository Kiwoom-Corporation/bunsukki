import { useState } from "react";
import { BrokerLogo, Chevron, TopBar } from "../components/bits";
import type { Account } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 계좌 관리 (마이페이지 → 계좌 관리 '전체 보기')
//   계좌마다: 다시 분석하기 · 삭제하기. 키움증권 계좌는 기본 계좌라 삭제가 없다. 맨 아래 계좌 추가.
export default function Accounts({ accounts, onBack, onAdd, onReanalyze, onRemove }: {
  accounts: Account[];
  onBack: () => void;
  onAdd: () => void;
  onReanalyze: (id: string) => void;
  onRemove: (id: string) => void;
}) {
  // 키움증권 계좌가 항상 맨 앞 (나머지는 연결한 순서 그대로)
  const ordered = [...accounts].sort((a, b) =>
    Number(b.result.account.broker.includes("키움")) - Number(a.result.account.broker.includes("키움")));
  const [asking, setAsking] = useState("");   // 삭제를 한 번 더 확인 중인 계좌 id

  return (
    <section className="screen detail">
      <TopBar title="계좌 관리" onBack={onBack} />
      <p className="ac-count">연결된 계좌 {accounts.length}개</p>
      {ordered.map((a) => {
        const acc = a.result.account;
        const fixed = acc.broker.includes("키움");
        return (
          <div className="card ac-card" key={a.id}>
            <div className="ac-top">
              <BrokerLogo broker={acc.broker} size={44} />
              <div>
                <b>{acc.broker} · {acc.label}{acc.masked ? `(${acc.masked})` : ""}</b>
                <small>최근 분석: {a.result.asof.replaceAll("-", ".")} / 유형: {a.result.hero.type.character}</small>
              </div>
            </div>
            <div className={`ac-btns ${fixed ? "one" : ""}`}>
              <button onClick={() => onReanalyze(a.id)}>다시 분석하기</button>
              {!fixed && (asking === a.id ? (
                <button className="del" onClick={() => { setAsking(""); onRemove(a.id); }}>정말 삭제할까요? 삭제</button>
              ) : (
                <button className="del" onClick={() => setAsking(a.id)}>삭제하기</button>
              ))}
            </div>
          </div>
        );
      })}
      <button className="ac-add" onClick={onAdd}>
        <span className="plus" aria-hidden>+</span>
        <b>계좌 추가</b>
        <Chevron />
      </button>
      <p className="foot-note">계좌를 삭제하면 영웅본색 서비스에서만 연결이 해제됩니다.<br />키움증권 마이데이터 연결은 기존대로 유지됩니다.</p>
    </section>
  );
}
