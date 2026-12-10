import { useEffect, useRef, useState, type ReactNode, useLayoutEffect, type CSSProperties } from "react";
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

// 제목 옆 물음표: 누르면 말풍선 설명 (Figma 'Group 29 · 30' 분홍 말풍선).
//   text = 글만 있는 말풍선, children = 그림이 들어간 큰 말풍선. up 이면 물음표 위로 뜬다.
//   말풍선이 화면(.phone) 밖으로 나가지 않게 옆으로 밀고, 꼬리는 늘 물음표를 가리킨다.
export function Help({ text, children, up, tail = 111 }: {
  text?: string; children?: ReactNode; up?: boolean;
  tail?: number; // 말풍선 왼쪽 끝에서 꼬리까지 (자리가 넉넉할 때)
}) {
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState<{ left: number; tail: number } | null>(null);
  const ref = useRef<HTMLSpanElement>(null);
  const pop = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: Event) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", close);
    window.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", close); window.removeEventListener("keydown", esc); };
  }, [open]);
  useLayoutEffect(() => {
    if (!open || !ref.current || !pop.current) { setPos(null); return; }
    const btn = ref.current.getBoundingClientRect();
    const host = (ref.current.closest(".phone") ?? document.documentElement).getBoundingClientRect();
    const w = pop.current.offsetWidth, mid = btn.left + btn.width / 2, pad = 12;
    const left = Math.max(host.left + pad, Math.min(mid - tail, host.right - pad - w));
    setPos({ left: left - btn.left, tail: Math.max(16, Math.min(mid - left, w - 16)) });
  }, [open, tail]);
  return (
    <span className="help-wrap" ref={ref}>
      <button type="button" className="help" aria-label="설명 보기" aria-expanded={open}
              onClick={(e) => { e.stopPropagation(); setOpen(!open); }}>?</button>
      {open && (
        <span ref={pop} className={`help-pop ${up ? "up" : ""} ${children ? "rich" : ""}`} role="tooltip" onClick={() => setOpen(false)}
              style={{ left: pos?.left ?? 0, visibility: pos ? "visible" : "hidden", "--tail": `${pos?.tail ?? tail}px` } as CSSProperties}>
          {children ?? text}
        </span>
      )}
    </span>
  );
}

// '영웅 수익률이란?' 말풍선 속 그림 (Figma '영웅 수익률 · 계산 방식 설명'): 유사 종목 찾기(40~20거래일 전) → 매수 → 수익률 확인(현재까지)
export function ReturnHelp() {
  return (
    <>
      <b className="hp-title">영웅 수익률이란?</b>
      <span className="hp-body">당시 선정한 종목을 매수했다고 가정해 현재까지의 수익률을 보여줘요. 수수료·세금·배당은 반영하지 않아요.</span>
      <span className="hp-legend"><span>유사 종목 찾기</span><span>수익률 확인</span></span>
      <svg viewBox="0 0 318 130" width="100%" aria-hidden>
        <path transform="translate(2 2.82)" fill="#ead5df"
              d="M149 0H8C3.58172 0 0 4.053 0 9.05263V113.158C0 118.158 3.58172 122.211 8 122.211H149C153.418 122.211 157 118.158 157 113.158V9.05263C157 4.053 153.418 0 149 0Z" />
        <path transform="translate(10 52.61)" fill="none" stroke="#c18ea1" strokeWidth="1.4" strokeDasharray="3 4"
              d="M0 54.3158C20 54.3158 33 50.9211 53 53.1842C73 55.4474 79 38.4737 95 39.6053C111 40.7368 117 4.5263 149 0" />
        <path transform="translate(8.75 51.36)" fill="none" stroke="#c18ea1" strokeWidth="2.5" strokeLinecap="round"
              d="M1.25 51.0395C21.25 51.0395 35.25 47.6447 54.25 49.9079C73.25 52.1711 82.25 35.1974 96.25 35.1974C110.25 35.1974 118.25 1.25 150.25 1.25" />
        <path d="M159 52.61H310" stroke="#c18ea1" strokeOpacity=".7" strokeDasharray="3 3" />
        <path d="M159 14.13V129.55" stroke="#a28b97" strokeDasharray="3 3" />
        <path transform="translate(157.75 20.8)" fill="none" stroke="#f04452" strokeWidth="2.5" strokeLinecap="round"
              d="M1.25 31.8029C23.25 32.9345 31.25 71.4081 51.25 52.1713C71.25 32.9345 77.25 37.4608 91.25 41.9871C105.25 46.5134 117.25 9.1713 132.25 13.6976C147.25 18.2239 142.25 4.64498 152.25 1.25024" />
        <ellipse cx="159" cy="52.61" rx="4" ry="4.53" fill="#261e31" />
        <ellipse cx="310" cy="22.05" rx="3.5" ry="3.96" fill="#f04452" />
      </svg>
      <span className="hp-axis"><span>40거래일 전</span><span>20거래일 전 · 매수</span><span>현재</span></span>
    </>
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
