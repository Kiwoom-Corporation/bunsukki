import { useEffect, useState, type ReactNode } from "react";
import { hero } from "../heroes";

const LOGO_COLORS = ["#1428a0", "#e4002b", "#005eb8", "#00a651", "#f37321", "#6b3fa0", "#0a7e8c", "#c8102e", "#2d2d2d", "#00704a"];

// 종목 로고: public/logos/종목코드.png (코스피200 201종목, Figma '코스피200 종목 로고 · 이름'에서 잘라 냄).
// 이미지가 없는 종목은 종목명 첫 글자 동그라미로 대신한다.
export function StockLogo({ name, code, size = 37 }: { name: string; code: string; size?: number }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [code]);
  if (!failed) {
    return (
      <span className="logo img" style={{ width: size, height: size }}>
        <img src={`/logos/${code}.png`} alt={name} width={size} height={size} onError={() => setFailed(true)} />
      </span>
    );
  }
  const c = LOGO_COLORS[[...code].reduce((a, ch) => a + ch.charCodeAt(0), 0) % LOGO_COLORS.length];
  return (
    <span className="logo" style={{ background: c, width: size, height: size, fontSize: size * 0.4 }}>
      {name.slice(0, 1)}
    </span>
  );
}

export function Avatar({ character, size = 40 }: { character: string; size?: number }) {
  const h = hero(character);
  return (
    <span className="ava" style={{ background: h.ava, width: size, height: size }}>
      {h.img && <img src={h.img} alt={character} />}
    </span>
  );
}

export function BackIcon() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden>
      <path d="M15 5l-7 7 7 7" fill="none" stroke="#191f28" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function TopBar({ title, onBack, right }: { title?: string; onBack?: () => void; right?: ReactNode }) {
  return (
    <header className="topbar">
      {onBack ? (
        <button className="icon-btn" onClick={onBack} aria-label="뒤로">
          <BackIcon />
        </button>
      ) : (
        <span />
      )}
      {title && <h2>{title}</h2>}
      <span className="topbar-right">{right}</span>
    </header>
  );
}

export function Note() {
  return (
    <div className="note">
      <b>알려드립니다!</b>
      <ul>
        <li>과거의 운용실적이 미래의 수익률을 보장하는 것은 아닙니다.</li>
        <li>본 서비스에서 제공하는 분석 정보는 투자 참고사항이며, 특정 종목의 추천이나 투자 권유를 목적으로 하지 않습니다.</li>
        <li>모든 투자에 대한 최종 판단과 그에 따른 책임은 투자자 본인에게 있습니다.</li>
      </ul>
    </div>
  );
}

export function Quote({ text }: { text: string }) {
  return (
    <div className="quote">
      <i>“</i>
      <span>{text}</span>
      <i>”</i>
    </div>
  );
}
