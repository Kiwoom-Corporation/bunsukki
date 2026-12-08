import { useEffect, useRef, useState, type ReactNode } from "react";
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

// 증권사 로고. 찾는 순서: public/brokers/<slug>.png (증권사 전용 로고를 넣으면 이것부터) → public/logos/<종목코드>.png
//   (이미 있는 코스피200 로고: 증권사 또는 같은 금융그룹) → 증권사 이름 첫 글자 동그라미
const BROKERS: [RegExp, string, string][] = [
  [/키움/, "kiwoom", "039490"],
  [/신한/, "shinhan", "055550"],
  [/하나/, "hana", "086790"],
  [/나무|NH|엔에이치/i, "nh", "005940"],
  [/삼성/, "samsung", "016360"],
  [/미래에셋/, "mirae", "006800"],
  [/한국투자|한투/, "kis", "071050"],
];
export function BrokerLogo({ broker, size = 40 }: { broker: string; size?: number }) {
  const hit = BROKERS.find(([re]) => re.test(broker));
  const srcs = hit ? [`/brokers/${hit[1]}.png`, `/logos/${hit[2]}.png`] : [];
  const [i, setI] = useState(0);
  useEffect(() => setI(0), [broker]);
  if (i < srcs.length) {
    return (
      <span className="logo img" style={{ width: size, height: size }} title={broker}>
        <img src={srcs[i]} alt={broker} width={size} height={size} onError={() => setI(i + 1)} />
      </span>
    );
  }
  return <span className="broker" style={{ width: size, height: size }} title={broker}>{broker.slice(0, 1) || "?"}</span>;
}

// face: 전신 그림 대신 얼굴만 있는 그림을 쓴다 (전체 영웅 순위). 얼굴 그림이 없는 캐릭터는 전신 그림
export function Avatar({ character, size = 40, face = false }: { character: string; size?: number; face?: boolean }) {
  const h = hero(character);
  const src = face && h.face ? h.face : h.img;
  return (
    <span className={`ava${face && h.face ? " face" : ""}`} style={{ background: h.ava, width: size, height: size }}>
      {src && <img src={src} alt={character} />}
    </span>
  );
}

// 그 형으로 판정된 코스피200 종목이 3개보다 적은 날: 안 닮은 종목으로 채우지 않고 알려 준다
export function FewStocks({ character, n }: { character: string; n: number }) {
  if (n >= 3) return null;
  return <p className="few">{n === 0 ? `오늘은 ${character}형 종목이 없어요` : `오늘은 ${character}형 종목이 ${n}개뿐이에요`}</p>;
}

export function BackIcon() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden>
      <path d="M15 5l-7 7 7 7" fill="none" stroke="#261e31" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// 오른쪽 꺾쇠 (전체 보기 › · 마이페이지 ›)
export function Chevron() {
  return (
    <svg viewBox="0 0 6 10" width="6" height="10" aria-hidden>
      <path d="M1 1l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// 제목 옆 물음표 (누르거나 올리면 설명)
export function Help({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", close);
    window.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", close); window.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <span className="help-wrap" ref={ref}>
      <button type="button" className="help" aria-label="설명 보기" aria-expanded={open}
              onClick={(e) => { e.stopPropagation(); setOpen(!open); }}>?</button>
      {open && <span className="help-pop" role="tooltip" onClick={() => setOpen(false)}>{text}</span>}
    </span>
  );
}

export function TopBar({ title, onBack, right }: { title?: ReactNode; onBack?: () => void; right?: ReactNode }) {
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

// 홈 · 마이페이지 위쪽: 탭 두 개 + 오른쪽 알림(종) 버튼. 안 읽은 알림이 있으면 빨간 점.
export function HomeHeader({ tab, onTab, onAlarm, unread = 0 }: {
  tab: "home" | "my";
  onTab: (t: "home" | "my") => void;
  onAlarm: () => void;
  unread?: number;
}) {
  return (
    <div className="rk-head">
      <nav className="rk-tabs">
        <button className={tab === "home" ? "on" : ""} onClick={() => onTab("home")} aria-current={tab === "home"}>홈</button>
        <button className={tab === "my" ? "on" : ""} onClick={() => onTab("my")} aria-current={tab === "my"}>마이페이지</button>
      </nav>
      <button className="bell" onClick={onAlarm} aria-label={unread ? `알림 ${unread}개 안 읽음` : "알림"}>
        <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden fill="none" stroke="#261e31" strokeWidth="1.8"
             strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z" />
          <path d="M10 20.5a2 2 0 0 0 4 0" />
        </svg>
        {unread > 0 && <i className="dot" />}
      </button>
    </div>
  );
}

// 즐겨찾기 별 (노란 별 = 즐겨찾기함)
export function StarIcon({ on, size = 18 }: { on: boolean; size?: number }) {
  return (
    <svg className={`star ${on ? "on" : ""}`} width={size} height={size} viewBox="0 0 24 24" aria-hidden>
      <path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" />
    </svg>
  );
}
