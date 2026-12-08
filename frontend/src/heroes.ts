// 캐릭터 9명: 그림과 카드 색은 Figma '카드' 프레임의 영웅 카드(앞면)에서, 얼굴 그림(face)은 '얼굴 시트'에서 가져왔다
// 형(key) ↔ 캐릭터 매칭은 서버(similar_chart/chart_match.py SHAPES ← data/pattern_templates.json)가 정한다.
// 9명: 관우 · 사마의 · 초선 · 유비 · 동탁 · 조조 · 여포 · 제갈량 · 장비 (기획 자료의 9형 영웅 카드)

export interface HeroMeta {
  img: string;
  face?: string; // 얼굴만 있는 그림 (전체 영웅 순위). 없으면 img 를 쓴다
  card: string; // 영웅 카드 색
  tile: string; // '이 유형과 맞는 종목' 왼쪽 타일
  ava: string; // 순위 아이콘 배경
  instinct: string; // "○○ 본능은 · ○○" 에 쓸 별칭. 비워 두면 형 이름을 쓴다
}

export const HEROES: Record<string, HeroMeta> = {
  관우: { img: "/img/gwanwoo.png", face: "/img/face/gwanwoo.png", card: "#dbe7ce", tile: "#dbe7ce", ava: "#dbe7ce", instinct: "" },
  사마의: { img: "/img/samaui.png", face: "/img/face/samaui.png", card: "#dfdeef", tile: "#dfdeef", ava: "#dfdeef", instinct: "" },
  초선: { img: "/img/choseon.png", face: "/img/face/choseon.png", card: "#ffeaf1", tile: "#ffeaf1", ava: "#ffeaf1", instinct: "" },
  조조: { img: "/img/jojo.png", face: "/img/face/jojo.png", card: "#eedef6", tile: "#eedef6", ava: "#eedef6", instinct: "" },
  제갈량: { img: "/img/jegalryang.png", face: "/img/face/jegalryang.png", card: "#eaf0f6", tile: "#eaf0f6", ava: "#eaf0f6", instinct: "" },
  // 아래 셋은 예전 결과(초선·조조·제갈량으로 바꾸기 전)에 남아 있는 이름
  원소: { img: "/img/wonso.svg", card: "#e9dfcd", tile: "#e9dfcd", ava: "#e9dfcd", instinct: "" },
  유비: { img: "/img/yubi.png", face: "/img/face/yubi.png", card: "#eaeed4", tile: "#eaeed4", ava: "#eaeed4", instinct: "" },
  동탁: { img: "/img/dongtak.png", face: "/img/face/dongtak.png", card: "#edd8e0", tile: "#edd8e0", ava: "#edd8e0", instinct: "" },
  주유: { img: "/img/juyu.png", card: "#e9dfcd", tile: "#e9dfcd", ava: "#e9dfcd", instinct: "" },
  여포: { img: "/img/yeopo.png", face: "/img/face/yeopo.png", card: "#fae3dd", tile: "#fae3dd", ava: "#fae3dd", instinct: "" },
  유선: { img: "/img/yuseon.svg", card: "#dcd9ea", tile: "#dcd9ea", ava: "#dcd9ea", instinct: "" },
  장비: { img: "/img/jangbi.png", face: "/img/face/jangbi.png", card: "#f2e5de", tile: "#f2e5de", ava: "#f2e5de", instinct: "" },
};

export const hero = (name: string): HeroMeta =>
  HEROES[name] ?? { img: "", card: "#ece8dd", tile: "#ece8dd", ava: "#ece8dd", instinct: "" };

// 화면에 표시할 사용자 이름 (?name=홍길동 으로 바꿀 수 있음)
export const USER_NAME =
  new URLSearchParams(window.location.search).get("name") ?? import.meta.env.VITE_USER_NAME ?? "성훈";
