// 캐릭터 9명: 그림(Figma '캐릭터 행'의 투명 PNG)과 카드 색 (Bad Move 팔레트: 연두 · 연보라 · 분홍 · 베이지)
// 형(key) ↔ 캐릭터 매칭은 서버(similar_chart/chart_match.py SHAPES ← data/pattern_templates.json)가 정한다.
// 사마의·원소·유선은 Figma에 아직 그림이 없어 이름 글자 그림(svg)으로 대신한다 → 그림이 생기면 public/img 에 넣고 img 경로만 바꾼다.

export interface HeroMeta {
  img: string;
  card: string; // 영웅 카드 색
  tile: string; // '이 유형과 맞는 종목' 왼쪽 타일
  ava: string; // 순위 아이콘 배경
  instinct: string; // "○○ 본능은 · ○○" 에 쓸 별칭. 비워 두면 형 이름을 쓴다
}

export const HEROES: Record<string, HeroMeta> = {
  관우: { img: "/img/gwanwoo.png", card: "#e6ebc3", tile: "#e6ebc3", ava: "#e6ebc3", instinct: "" },
  사마의: { img: "/img/samaui.svg", card: "#dcd9ea", tile: "#dcd9ea", ava: "#dcd9ea", instinct: "" },
  원소: { img: "/img/wonso.svg", card: "#e9dfcd", tile: "#e9dfcd", ava: "#e9dfcd", instinct: "" },
  유비: { img: "/img/yubi.png", card: "#e6ebc3", tile: "#e6ebc3", ava: "#e6ebc3", instinct: "" },
  동탁: { img: "/img/dongtak.png", card: "#e1ccd5", tile: "#e1ccd5", ava: "#e1ccd5", instinct: "" },
  주유: { img: "/img/juyu.png", card: "#e9dfcd", tile: "#e9dfcd", ava: "#e9dfcd", instinct: "" },
  여포: { img: "/img/yeopo.png", card: "#e1ccd5", tile: "#e1ccd5", ava: "#e1ccd5", instinct: "" },
  유선: { img: "/img/yuseon.svg", card: "#dcd9ea", tile: "#dcd9ea", ava: "#dcd9ea", instinct: "" },
  장비: { img: "/img/jangbi.png", card: "#e9dfcd", tile: "#e9dfcd", ava: "#e9dfcd", instinct: "" },
};

export const hero = (name: string): HeroMeta =>
  HEROES[name] ?? { img: "", card: "#ece8dd", tile: "#ece8dd", ava: "#ece8dd", instinct: "" };

// 화면에 표시할 사용자 이름 (?name=홍길동 으로 바꿀 수 있음)
export const USER_NAME =
  new URLSearchParams(window.location.search).get("name") ?? import.meta.env.VITE_USER_NAME ?? "성훈";
