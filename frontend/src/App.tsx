import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import Analyzing, { Done } from "./screens/Analyzing";
import Character from "./screens/Character";
import Connect, { type Source } from "./screens/Connect";
import Hero from "./screens/Hero";
import HeroDetail from "./screens/HeroDetail";
import Landing from "./screens/Landing";
import MatchStocks from "./screens/MatchStocks";
import Ranking from "./screens/Ranking";
import Tendency from "./screens/Tendency";
import type { Account, CharactersResponse, HeroView } from "./types";

// 화면 흐름 (Figma 최종): 랜딩 → 연결 → 분석 중 → 완료 → 경향 → 영웅 확인 → 자세히 보기(HeroDetail) / 순위·홈
type Screen =
  | "landing" | "connect" | "analyzing" | "done" | "tendency" | "hero" | "match" | "ranking"
  | "character" | "charMatch"; // 순위에서 다른 캐릭터를 눌렀을 때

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

  // 전에 연결한 계좌가 있으면 결과를 다시 불러와 순위/홈부터
  useEffect(() => {
    const ids = loadIds();
    if (!ids.length) return;
    Promise.allSettled(ids.map((id) => api.analysis(id))).then((rs) => {
      const ok = rs.flatMap((r) => (r.status === "fulfilled" ? [r.value] : []));
      if (!ok.length) return;
      setAccounts(ok);
      setCurrent(ok[0].id);
      setScreen((s) => (s === "landing" ? "ranking" : s));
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
    setScreen("analyzing");
    const ctl = new AbortController();
    abort.current = ctl;
    try {
      const res = src.kind === "sample" ? await api.analysis(src.id, ctl.signal) : await api.upload(src.file, ctl.signal);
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

  return (
    <main className="phone">
      {screen === "landing" && <Landing onStart={() => setScreen("connect")} />}
      {screen === "connect" && <Connect onPick={start} error={error} />}
      {screen === "analyzing" && (
        <Analyzing done={finished} onCancel={() => { abort.current?.abort(); setScreen("connect"); }} />
      )}
      {screen === "done" && <Done />}
      {screen === "tendency" && cur && (
        <Tendency data={cur.result} onBack={() => setScreen("connect")} onNext={() => setScreen("hero")} />
      )}
      {screen === "hero" && cur && (
        <Hero data={cur.result} onExit={() => setScreen("ranking")} onMore={() => setScreen("match")}
              onRanking={() => setScreen("ranking")} />
      )}
      {screen === "match" && curView && <HeroDetail view={curView} onBack={() => setScreen("hero")} />}
      {screen === "character" && charInfo && charView && (
        <Character info={charInfo} portfolio={charView.portfolio} ranking={charView.ranking}
                   onBack={() => setScreen("ranking")} onMore={() => setScreen("charMatch")} />
      )}
      {screen === "charMatch" && charView && <MatchStocks view={charView} onBack={() => setScreen("character")} />}
      {screen === "ranking" && (
        <Ranking accounts={accounts} ranking={ranking} asof={rankingAsof}
                 onOpen={(id) => { setCurrent(id); setScreen("hero"); }}
                 onPick={pickCharacter}
                 onAdd={() => setScreen("connect")} />
      )}
    </main>
  );
}
