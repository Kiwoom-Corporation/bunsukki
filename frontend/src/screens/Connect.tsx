import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { SampleAccount } from "../types";

// Figma 최종 · 마이데이터 연결 + 바텀시트(분석할 계좌 선택)
// '한 번에 연결' → 받아 둔 계좌(시연 원장 3개) 중 선택, '직접 연결'·'마이데이터 연동' → 거래원장 엑셀 업로드
export type Source = { kind: "sample"; id: string; broker: string } | { kind: "file"; file: File };

export default function Connect({ onPick, error }: { onPick: (s: Source) => void; error?: string }) {
  const [sheet, setSheet] = useState(false);
  const [accounts, setAccounts] = useState<SampleAccount[] | null>(null);
  const [loadErr, setLoadErr] = useState("");
  const [sel, setSel] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!sheet || accounts) return;
    api.samples().then(setAccounts).catch((e: Error) => setLoadErr(e.message));
  }, [sheet, accounts]);

  const chosen = accounts?.find((a) => a.id === sel);
  const pickFile = () => fileRef.current?.click();

  return (
    <section className="screen connect">
      <h1 className="connect-title">금융사 연결</h1>
      <p className="connect-sub">연결할 금융사를 선택해<br />내 자산을 한눈에 모아보세요</p>
      <ConnectArt />
      {error && <p className="error">{error}</p>}
      <div className="connect-actions">
        <button className="btn" onClick={() => setSheet(true)}>한 번에 연결</button>
        <button className="btn" onClick={pickFile}>직접 연결</button>
      </div>
      <input ref={fileRef} type="file" accept=".xlsx,.xls" hidden
             onChange={(e) => {
               const f = e.target.files?.[0];
               if (f) onPick({ kind: "file", file: f });
               e.target.value = "";
             }} />

      {sheet && (
        <div className="sheet-backdrop" onClick={() => setSheet(false)}>
          <div className="sheet" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="분석할 계좌 선택">
            <div className="handle" />
            <h3>분석할 계좌를 선택해 주세요</h3>
            <label className="select">
              <select value={sel} onChange={(e) => setSel(e.target.value)} disabled={!accounts}>
                <option value="">{accounts ? "계좌를 선택해 주세요" : loadErr || "계좌를 불러오고 있어요"}</option>
                {accounts?.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.broker} · {a.label}({a.masked})
                  </option>
                ))}
              </select>
              <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden>
                <path d="M6 9l6 6 6-6" fill="none" stroke="#4e5968" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </label>
            <button className="btn" disabled={!chosen}
                    onClick={() => chosen && onPick({ kind: "sample", id: chosen.id, broker: chosen.broker })}>
              분석 시작
            </button>
            <div className="sheet-foot">
              <p>다른 증권사 계좌를 연결하고 싶다면<br />마이데이터를 연동해 주세요</p>
              <button className="link" onClick={pickFile}>마이데이터 연동 ›</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

// Figma의 3D 일러스트 자리. frontend/public/img/connect.png 를 넣으면 그 그림을 쓴다.
function ConnectArt() {
  const [img, setImg] = useState(true);
  return img ? (
    <img className="connect-art" src="/img/connect.png" alt="" onError={() => setImg(false)} />
  ) : (
    <svg className="connect-art" viewBox="0 0 270 280" aria-hidden>
      <ellipse cx="60" cy="210" rx="40" ry="14" fill="#eef1f8" />
      <rect x="85" y="30" width="110" height="200" rx="22" fill="#d9ddf5" />
      <rect x="93" y="40" width="94" height="180" rx="16" fill="#fff" />
      <rect x="105" y="150" width="16" height="50" rx="4" fill="#f2a93b" />
      <rect x="128" y="125" width="16" height="75" rx="4" fill="#d7469b" />
      <rect x="151" y="105" width="16" height="95" rx="4" fill="#6f63e8" />
      <circle cx="160" cy="75" r="22" fill="none" stroke="#ff7aa8" strokeWidth="10" />
      <circle cx="40" cy="120" r="14" fill="#f2c46d" />
      <circle cx="230" cy="70" r="10" fill="#f2c46d" />
      <ellipse cx="225" cy="150" rx="28" ry="14" fill="#f3f5fb" />
    </svg>
  );
}
