// 캐릭터 9명: 그림(Figma '캐릭터 행'의 투명 PNG)과 카드 색
// 형(key) ↔ 캐릭터 매칭은 서버(similar_chart/chart_match.py SHAPES ← data/pattern_templates.json)가 정한다.
// 사마의·원소·유선은 Figma에 아직 그림이 없어 이름 글자 그림(svg)으로 대신한다 → 그림이 생기면 public/img 에 넣고 img 경로만 바꾼다.

export interface HeroMeta {
  img: string;
  card: string; // 영웅 카드 바깥 색 (가운데는 흰색으로 번짐)
  tile: string; // '이 유형과 맞는 종목' 왼쪽 타일
  ava: string; // 순위 아이콘 배경
  instinct: string; // "○○ 본능은 · ○○" 에 쓸 별칭. 비워 두면 형 이름을 쓴다
}

export const HEROES: Record<string, HeroMeta> = {
  관우: { img: "/img/gwanwoo.png", card: "#e5ede1", tile: "#e9f0e5", ava: "#e5ede1", instinct: "" },
  사마의: { img: "/img/samaui.svg", card: "#e2e3f3", tile: "#e8e9f6", ava: "#e2e3f3", instinct: "" },
  원소: { img: "/img/wonso.svg", card: "#f5ecd6", tile: "#f7f0df", ava: "#f5ecd6", instinct: "" },
  유비: { img: "/img/yubi.png", card: "#e9f1d9", tile: "#edf4e1", ava: "#e9f1d9", instinct: "" },
  동탁: { img: "/img/dongtak.png", card: "#ecd6e3", tile: "#f0dee8", ava: "#ecd6e3", instinct: "" },
  주유: { img: "/img/juyu.png", card: "#fbe4e1", tile: "#fceae8", ava: "#fbe4e1", instinct: "" },
  여포: { img: "/img/yeopo.png", card: "#fdeeed", tile: "#f9e8e6", ava: "#f9e3e1", instinct: "" },
  유선: { img: "/img/yuseon.svg", card: "#dfeef0", tile: "#e6f2f3", ava: "#dfeef0", instinct: "" },
  장비: { img: "/img/jangbi.png", card: "#f0dbd0", tile: "#f3e3da", ava: "#f0dbd0", instinct: "" },
};

export const hero = (name: string): HeroMeta =>
  HEROES[name] ?? { img: "", card: "#f2f4f6", tile: "#f2f4f6", ava: "#f2f4f6", instinct: "" };

// 화면에 표시할 사용자 이름 (?name=홍길동 으로 바꿀 수 있음)
export const USER_NAME =
  new URLSearchParams(window.location.search).get("name") ?? import.meta.env.VITE_USER_NAME ?? "성훈";
