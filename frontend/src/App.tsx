import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { buildNotices, type Notice } from "./notices";
import { loadFavs, loadRead, markAdded, saveFavs, saveRead } from "./prefs";
import Alarm from "./screens/Alarm";
import Analyzing, { Done } from "./screens/Analyzing";
import Character from "./screens/Character";
import Connect, { type Source } from "./screens/Connect";
import Hero from "./screens/Hero";
import HeroDetail from "./screens/HeroDetail";
import Landing from "./screens/Landing";
import MyPage from "./screens/MyPage";
import Ranking from "./screens/Ranking";
import Stocks from "./screens/Stocks";
import Tendency from "./screens/Tendency";
import type { Account, CharactersResponse, HeroView } from "./types";

// 화면 흐름 (Figma Re-design · Bad Move 컬러): 랜딩 → 계좌 선택 시트(connect) → 분석 중 → 완료 → 경향 → 영웅 확인 → 자세히 보기(HeroDetail) / 순위·홈
//   홈(ranking) ↔ 마이페이지(mypage) 탭, 두 화면 오른쪽 위 종 → 알림(alarm)
type Screen =
  | "landing" | "connect" | "analyzing" | "done" | "tendency" | "hero" | "match" | "ranking"
  | "mypage" | "alarm"
  | "stocks" | "charStocks" // 영웅 상세 → 종목 구성 (내 영웅 · 다른 캐릭터)
  | "character" | "charMatch"; // 순위·마이페이지·알림에서 다른 캐릭터를 눌렀을 때

const KEY = "hero-style:accounts";
const loadIds = (): string[] => {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "[]");
  } catch {
    return [];
  }
};
const saveIds = (ids: string[]) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(ids));
  } catch {
    /* 저장 불가 환경 */
  }
};

export default function App() {
  const [screen, setScreen] = useState<Screen>("landing");
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [current, setCurrent] = useState<string>("");
  const [finished, setFinished] = useState(false);
  const [error, setError] = useState("");
  const [chars, setChars] = useState<CharactersResponse | null>(null);
  const [charKey, setCharKey] = useState("");
  const abort = useRef<AbortController | null>(null);
  const [back, setBack] = useState<Screen>("ranking");      // 캐릭터 카드에서 돌아갈 화면
  const [reportBack, setReportBack] = useState<Screen>("connect"); // 경향(리포트)에서 뒤로: 방금 분석했으면 계좌 선택, 지난 리포트면 마이페이지
  const [alarmBack, setAlarmBack] = useState<Screen>("ranking"); // 알림에서 돌아갈 화면 (홈 · 마이페이지)
  const [favPick, setFavPick] = useState<string[] | null>(loadFavs);   // null = 아직 고른 적 없음 → 내 영웅들
  const [read, setRead] = useState<Set<string>>(() => new Set(loadRead()));

  // 전에 연결한 계좌가 있으면 결과를 다시 불러온다. 첫 화면은 항상 랜딩 (홈·마이페이지는 랜딩의 '마이페이지 ›'로)
  useEffect(() => {
    const ids = loadIds();
    if (!ids.length) return;
    Promise.allSettled(ids.map((id) => api.analysis(id))).then((rs) => {
      const ok = rs.flatMap((r) => (r.status === "fulfilled" ? [r.value] : []));
      if (!ok.length) return;
      setAccounts(ok);
      setCurrent(ok[0].id);
    });
  }, []);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [screen]);

  // 계좌마다 카드 한 장: 같은 계좌(증권사·계좌명·끝자리)를 다시 분석하면 새 결과로 바꾼다
  const accountKey = (x: Account) => {
    const c = x.result.account;
    return `${c.broker}|${c.label}|${c.masked}`;
  };
  const addAccount = useCallback((a: Account) => {
    setAccounts((prev) => {
      const next = [...prev.filter((x) => x.id !== a.id && accountKey(x) !== accountKey(a)), a];
      saveIds(next.map((x) => x.id));
      return next;
    });
    setCurrent(a.id);
  }, []);

  const start = async (src: Source) => {
    setError("");
    setFinished(false);
    setReportBack("connect");
    setScreen("analyzing");
    const ctl = new AbortController();
    abort.current = ctl;
    try {
      const res = src.kind === "sample" ? await api.analysis(src.id, ctl.signal) : await api.upload(src.file, ctl.signal);
      markAdded(res.id);
      addAccount(res);
      setFinished(true);
      setTimeout(() => setScreen("done"), 600);
      setTimeout(() => setScreen("tendency"), 1900);
    } catch (e) {
      if (ctl.signal.aborted) return;
      setError((e as Error).message);
      setScreen("connect");
    }
  };

  // 전체 영웅 순위에서 캐릭터를 눌렀을 때: 내 영웅이면 그 계좌 화면, 아니면 캐릭터 카드
  const pickCharacter = async (key: string) => {
    setBack(screen === "character" || screen === "charMatch" || screen === "charStocks" ? back : screen);
    const own = accounts.find((a) => a.result.hero.type.key === key);
    if (own) {
      setCurrent(own.id);
      setScreen("hero");
      return;
    }
    setCharKey(key);
    if (!chars) {
      try {
        setChars(await api.characters());
      } catch {
        return;
      }
    }
    setScreen("character");
  };

  const cur = accounts.find((a) => a.id === current) ?? accounts[0];
  const curView: HeroView | null = cur
    ? { ...cur.result.hero.type, portfolio: cur.result.hero.portfolio, ranking: cur.result.ranking }
    : null;
  const charInfo = chars?.characters.find((c) => c.key === charKey);
  const charView: HeroView | null =
    chars && charInfo ? { ...charInfo, portfolio: chars.portfolios[charKey] ?? [], ranking: chars.ranking } : null;
  // 전체 순위와 그 날짜는 같은 결과에서: 계좌들 중 가장 최근 기준일(asof)의 결과를 쓴다
  const latest = accounts.reduce<Account | undefined>(
    (best, a) => (!best || a.result.asof > best.result.asof ? a : best), undefined);
  const ranking = latest?.result.ranking ?? [];
  const rankingAsof = latest?.result.asof ?? "";

  // 즐겨찾기 (형 key). 고른 적 없으면 내 영웅들이 기본
  const favs = favPick ?? [...new Set(accounts.map((a) => a.result.hero.type.key))];
  const toggleFav = (key: string) => {
    const next = favs.includes(key) ? favs.filter((k) => k !== key) : [...favs, key];
    setFavPick(next);
    saveFavs(next);
  };

  // 알림
  const notices = useMemo(() => buildNotices(accounts, ranking, rankingAsof, favs),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [accounts, ranking, rankingAsof, favs.join()]);
  const unread = notices.filter((n) => !read.has(n.id)).length;
  const markRead = (ids: string[]) => {
    const next = new Set([...read, ...ids]);
    setRead(next);
    saveRead([...next]);
  };
  const openNotice = (n: Notice) => {
    if (n.go.kind === "hero") {
      setCurrent(n.go.id);
      setScreen("hero");
    } else if (n.go.kind === "char") {
      pickCharacter(n.go.key);
    } else {
      setScreen("ranking");
    }
  };
  const tab = (t: "home" | "my") => setScreen(t === "home" ? "ranking" : "mypage");
  const openAlarm = () => {
    setAlarmBack(screen === "mypage" ? "mypage" : "ranking");
    setScreen("alarm");
  };

  return (
    <main className="phone">
      {screen === "landing" && <Landing onStart={() => setScreen("connect")} onMyPage={() => setScreen("mypage")} />}
      {screen === "connect" && (
        <Connect onPick={start} error={error} onClose={() => setScreen(accounts.length ? "ranking" : "landing")} />
      )}
      {screen === "analyzing" && (
        <Analyzing done={finished} onCancel={() => { abort.current?.abort(); setScreen("connect"); }} />
      )}
      {screen === "done" && <Done />}
      {screen === "tendency" && cur && (
        <Tendency data={cur.result} onBack={() => setScreen(reportBack)} onNext={() => setScreen("hero")} />
      )}
      {screen === "hero" && cur && (
        <Hero data={cur.result} fav={favs.includes(cur.result.hero.type.key)} onFav={() => toggleFav(cur.result.hero.type.key)}
              onExit={() => setScreen("ranking")} onMore={() => setScreen("match")}
              onRanking={() => setScreen("ranking")} />
      )}
      {screen === "match" && curView && (
        <HeroDetail view={curView} onBack={() => setScreen("hero")} onAll={() => setScreen("stocks")}
                    fav={favs.includes(curView.key)} onFav={() => toggleFav(curView.key)} />
      )}
      {screen === "character" && charInfo && charView && (
        <Character info={charInfo} portfolio={charView.portfolio} ranking={charView.ranking}
                   onBack={() => setScreen(back)} onMore={() => setScreen("charMatch")} />
      )}
      {screen === "charMatch" && charView && (
        <HeroDetail view={charView} onBack={() => setScreen("character")} onAll={() => setScreen("charStocks")}
                    fav={favs.includes(charView.key)} onFav={() => toggleFav(charView.key)} />
      )}
      {screen === "stocks" && curView && <Stocks view={curView} onBack={() => setScreen("match")} />}
      {screen === "charStocks" && charView && <Stocks view={charView} onBack={() => setScreen("charMatch")} />}
      {screen === "ranking" && (
        <Ranking accounts={accounts} ranking={ranking} asof={rankingAsof}
                 onOpen={(id) => { setCurrent(id); setScreen("hero"); }}
                 onPick={pickCharacter}
                 onAdd={() => setScreen("connect")}
                 favs={favs} unread={unread} onFav={toggleFav} onAlarm={openAlarm} onTab={tab} />
      )}
      {screen === "mypage" && (
        <MyPage accounts={accounts} heroes={ranking} favs={favs} unread={unread}
                onOpen={(id) => { setCurrent(id); setReportBack("mypage"); setScreen("tendency"); }}
                onPick={pickCharacter} onFav={toggleFav} onAdd={() => setScreen("connect")} onAlarm={openAlarm} onTab={tab} />
      )}
      {screen === "alarm" && (
        <Alarm notices={notices} read={read} onRead={(id) => markRead([id])}
               onReadAll={() => markRead(notices.map((n) => n.id))}
               onOpen={openNotice} onBack={() => setScreen(alarmBack)} />
      )}
    </main>
  );
}
