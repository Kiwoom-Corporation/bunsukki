import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Chevron } from "../components/bits";
import type { SampleAccount } from "../types";
import Landing from "./Landing";

// Figma 'Re-design · Bad Move 컬러' · 랜딩 위 바텀시트(분석할 계좌 선택)
// 계좌 선택 → 받아 둔 계좌(시연 원장) 분석, '마이데이터 연동' → 거래원장 엑셀 업로드
export type Source = { kind: "sample"; id: string; broker: string } | { kind: "file"; file: File };

export default function Connect({ onPick, onClose, error }: {
  onPick: (s: Source) => void;
  onClose: () => void;
  error?: string;
}) {
  const [accounts, setAccounts] = useState<SampleAccount[] | null>(null);
  const [loadErr, setLoadErr] = useState("");
  const [sel, setSel] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.samples().then(setAccounts).catch((e: Error) => setLoadErr(e.message));
  }, []);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);

  const chosen = accounts?.find((a) => a.id === sel);
  const pickFile = () => fileRef.current?.click();
  void pickFile;   // 지금은 '마이데이터 연동' 버튼에 연결하지 않는다

  return (
    <>
      <Landing onStart={() => undefined} />
      <input ref={fileRef} type="file" accept=".xlsx,.xls" hidden
             onChange={(e) => {
               const f = e.target.files?.[0];
               if (f) onPick({ kind: "file", file: f });
               e.target.value = "";
             }} />
      <div className="sheet-backdrop" onClick={onClose}>
        <div className="pick-sheet" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="분석할 계좌 선택">
          <div className="handle" />
          <h3>분석할 계좌를 선택해 주세요</h3>
          <div className="pick-field">
            {error && <p className="error">{error}</p>}
            <label className="select">
              <select className={sel ? "" : "empty"} value={sel} onChange={(e) => setSel(e.target.value)} disabled={!accounts}>
                <option value="">{accounts ? "계좌를 선택해 주세요" : loadErr || "계좌를 불러오고 있어요"}</option>
                {accounts?.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.broker} · {a.label}({a.masked})
                  </option>
                ))}
              </select>
              <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden>
                <path d="M6 9l6 6 6-6" fill="none" stroke="#261e31" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </label>
            <button className="btn" disabled={!chosen}
                    onClick={() => chosen && onPick({ kind: "sample", id: chosen.id, broker: chosen.broker })}>
              분석 시작
            </button>
            <div className="sheet-foot">
              <p>다른 증권사 계좌를 연결하고 싶다면<br />마이데이터를 연동해 주세요</p>
              {/* 시연용: 손 모양 커서만 보이고 눌러도 아무 일도 일어나지 않는다 (엑셀 업로드 연결은 pickFile 로 되살릴 수 있다) */}
              <button type="button" className="link" style={{ cursor: "pointer" }}>마이데이터 연동 <Chevron /></button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
