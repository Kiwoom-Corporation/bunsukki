// 캐릭터 10명: 그림(Figma '캐릭터 행'의 투명 PNG)과 카드 색
// 형(key) ↔ 캐릭터 매칭은 서버(similar_chart/chart_match.py SHAPES)가 정한다.

export interface HeroMeta {
  img: string;
  card: string; // 영웅 카드 바깥 색 (가운데는 흰색으로 번짐)
  tile: string; // '이 유형과 맞는 종목' 왼쪽 타일
  ava: string; // 순위 아이콘 배경
  instinct: string; // "○○ 본능은 · ○○형"
}

export const HEROES: Record<string, HeroMeta> = {
  여포: { img: "/img/yeopo.png", card: "#fdeeed", tile: "#f9e8e6", ava: "#f9e3e1", instinct: "급등 돌파형" },
  관우: { img: "/img/gwanwoo.png", card: "#e5ede1", tile: "#e9f0e5", ava: "#e5ede1", instinct: "추세 추종형" },
  조조: { img: "/img/jojo.png", card: "#dde6f4", tile: "#e4ebf6", ava: "#dde6f4", instinct: "눌림목 포착형" },
  조자룡: { img: "/img/jowoon.png", card: "#dfeef9", tile: "#e5f1fa", ava: "#dfeef9", instinct: "V자 반전형" },
  제갈량: { img: "/img/jegalryang.png", card: "#dbefe7", tile: "#e2f2eb", ava: "#dbefe7", instinct: "바닥 설계형" },
  순욱: { img: "/img/sunuk.png", card: "#e1f2f2", tile: "#e7f5f5", ava: "#e1f2f2", instinct: "바닥 확인형" },
  초선: { img: "/img/choseon.png", card: "#fbe1e8", tile: "#fce7ec", ava: "#fbe1e8", instinct: "고점 유혹형" },
  유비: { img: "/img/yubi.png", card: "#e9f1d9", tile: "#edf4e1", ava: "#e9f1d9", instinct: "제자리 인내형" },
  동탁: { img: "/img/dongtak.png", card: "#ecd6e3", tile: "#f0dee8", ava: "#ecd6e3", instinct: "하락 포용형" },
  장비: { img: "/img/jangbi.png", card: "#f0dbd0", tile: "#f3e3da", ava: "#f0dbd0", instinct: "급락 맞불형" },
};

export const hero = (name: string): HeroMeta =>
  HEROES[name] ?? { img: "", card: "#f2f4f6", tile: "#f2f4f6", ava: "#f2f4f6", instinct: "" };

// 화면에 표시할 사용자 이름 (?name=홍길동 으로 바꿀 수 있음)
export const USER_NAME =
  new URLSearchParams(window.location.search).get("name") ?? import.meta.env.VITE_USER_NAME ?? "성훈";
