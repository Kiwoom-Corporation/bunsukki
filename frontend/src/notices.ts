import { loadAdded } from "./prefs";
import type { Account, RankingRow } from "./types";

// 알림: 서버에 따로 저장하지 않고, 지금 가진 분석 결과·순위·즐겨찾기로 만든다.
//   id 에 기준일(asof)을 넣어서 순위가 새로 나오면 새 알림(안 읽음)이 된다.
export type NoticeGo = { kind: "hero"; id: string } | { kind: "char"; key: string } | { kind: "ranking" };

export interface Notice {
  id: string;
  character: string; // 왼쪽 아이콘
  title: string;
  body: string;
  at: number; // ms
  go: NoticeGo;
}

// 받침 있으면 '이', 없으면 '가' (조자룡이 / 여포가)
const iga = (w: string) => {
  const c = w.charCodeAt(w.length - 1) - 0xac00;
  return c >= 0 && c <= 11171 && c % 28 ? "이" : "가";
};

// 순위는 평일 18시 배치로 나온다 (DEPLOY.md)
const asofTime = (asof: string) => new Date(`${asof}T18:00:00+09:00`).getTime();

export function buildNotices(accounts: Account[], ranking: RankingRow[], asof: string, favs: string[]): Notice[] {
  if (!asof) return [];
  const at = asofTime(asof);
  const added = loadAdded();
  const out: Notice[] = [];
  const myKeys = new Set<string>();

  for (const a of accounts) {
    const t = a.result.hero.type;
    myKeys.add(t.key);
    const acc = a.result.account;
    out.push({
      id: `ana:${a.id}`, character: t.character, title: "당신 안의 새로운 영웅은?",
      body: `${acc.broker}의 거래가 쌓였어요. 다시 분석해 보세요.`,
      at: added[a.id] ?? asofTime(a.result.asof), go: { kind: "hero", id: a.id },
    });
    const r = ranking.find((x) => x.key === t.key);
    if (r && r.rank != null) {   // 순위 없음(20거래일 전에 그 형이던 종목이 없음)이면 순위·수익률 알림을 만들지 않는다
      out.push({
        id: `rank:${a.id}:${asof}`, character: t.character, title: `${t.character}, 반격에 나섰어요!`,
        body: `${t.character}${iga(t.character)} 전체 영웅 ${ranking.length}명 중 ${r.rank}위에 올랐어요.`,
        at: at + 2, go: { kind: "hero", id: a.id },
      });
      if (r.series.length > 5) {   // 지난 5거래일 수익률을 낼 수 있을 때만
        out.push({
          id: `week:${a.id}:${asof}`, character: t.character, title: "이번 주 천하의 주인공은?",
          body: "내 영웅의 지난주 수익률 순위를 확인해 보세요.", at: at + 1, go: { kind: "hero", id: a.id },
        });
      }
    }
  }

  const top = ranking[0];
  if (top && top.rank != null) {
    out.push({
      id: `top:${asof}:${top.key}`, character: top.character, title: `${top.character}${iga(top.character)} 천하를 제패했어요!`,
      body: `${top.character}의 20거래일 수익률을 확인해 보세요.`, at: at + 3, go: { kind: "ranking" },
    });
  }

  for (const key of favs) {
    if (myKeys.has(key)) continue; // 내 영웅은 위에서 알림
    const r = ranking.find((x) => x.key === key);
    if (!r || r.rank == null) continue;
    out.push({
      id: `fav:${key}:${asof}`, character: r.character, title: `${r.character}, 왕좌를 위협하다`,
      body: `${r.character}의 20거래일 수익률을 확인해 보세요.`, at, go: { kind: "char", key },
    });
  }
  return out.sort((a, b) => b.at - a.at);
}

// 10분 전 · 3시간 전 · 어제 · 3일 전 · 12.01
export function ago(at: number, now = Date.now()): string {
  const m = Math.floor((now - at) / 60000);
  if (m < 1) return "방금";
  if (m < 60) return `${m}분 전`;
  if (isToday(at, now)) return `${Math.floor(m / 60)}시간 전`;
  const days = Math.round((startOfDay(now) - startOfDay(at)) / 86400000);
  if (days === 1) return "어제";
  if (days < 7) return `${days}일 전`;
  const d = new Date(at);
  return `${d.getMonth() + 1}.${String(d.getDate()).padStart(2, "0")}`;
}
const startOfDay = (t: number) => new Date(new Date(t).toDateString()).getTime();
export const isToday = (at: number, now = Date.now()) => startOfDay(at) === startOfDay(now);
