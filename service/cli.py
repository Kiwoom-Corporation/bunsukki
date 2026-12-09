"""
서비스 명령 (PC 로컬 파일 또는 SUPABASE_URL 이 있으면 Supabase)

    python -m service.cli snapshot            코스피200 스냅샷 계산·저장
    python -m service.cli samples             시연용 원장 3개 분석·저장 (snapshot 먼저)
    python -m service.cli analyze 원장.xlsx    원장 하나 분석 → 결과 JSON 경로 출력
    python -m service.cli comments [--force]  시연 계좌의 '차트 분석' 문구를 로컬 LLM으로 채워 저장
                                              (CHART_LLM_URL 없으면 Ollama http://localhost:11434/v1)
    python -m service.cli status              Supabase 데이터 날짜 확인 + PC(git) 시세와 비교
    python -m service.cli pull                Supabase 시세 → PC data/prices, data/prices_raw (git을 Supabase와 같게)
    python -m service.cli trim 2026-12-03     이 날짜 뒤 시세 줄을 Supabase와 PC 양쪽에서 지움 (장중에 받은 날 정리)
"""
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .chart_comment import carry_comments, fill_comments, llm_config
from .pipeline import analyze_ledger, build_snapshot
from .store import SAMPLES, LocalStore, SupabaseStore, get_store


def main(argv):
    store = get_store()
    cmd = argv[0] if argv else "samples"
    if cmd == "snapshot":
        from .store import ASOF_FREEZE
        dates, prices = ([argv[1]] if len(argv) > 1 else [None]), None
        if len(argv) < 2 and ASOF_FREEZE:
            # 기준일 고정: 그 날과 앞 두 거래일을 같은 기준으로 계산 → 종목 구성 변경 내역이 이틀치(예: 12.02, 12.03) 나온다
            import pandas as pd
            codes = store.kospi200()
            prices = store.prices(codes)
            cal = max((prices[c].index for c in codes if c in prices), key=len)
            dates = [d.strftime("%Y-%m-%d") for d in cal[cal <= pd.Timestamp(ASOF_FREEZE)][-3:]]
        for d in dates:                                   # 오래된 날부터 → 마지막에 저장되는 것이 기준일
            t = time.time()
            snap = build_snapshot(store, d, prices=prices)
            store.save_snapshot(snap)
            print(f"스냅샷 {snap['asof']} · 후보 {len(snap['candidates'])}종목 · "
                  f"종목 구성 {sum(len(v) for v in snap['portfolios'].values())}종목 · {time.time() - t:.1f}s")
            print("  순위:", " > ".join(f"{r['character']} {r['ret']:+.2f}%" if r["ret"] is not None else f"{r['character']} 순위 없음"
                                         for r in snap["ranking"]))
    elif cmd == "samples":
        snap = store.latest_snapshot()
        for key, s in SAMPLES.items():
            t = time.time()
            res = analyze_ledger(store.ledger(key), store, snap, broker=s["broker"], label=s["label"],
                                 masked=s["masked"])
            old = store.get_analysis(key)                # 같은 사례면 PC에서 만든 LLM 문장을 지키기
            kept = carry_comments(res["habits"], (old or {}).get("result", {}).get("habits"))
            store.save_analysis({"sample_key": key, "broker": s["broker"], "label": s["label"],
                                 "asof": res["asof"], "result": res})
            hero, hb = res["hero"]["type"], res["habits"]
            print(f"{s['broker']}: {hero['character']}({hero['name']}, {hero['share']}%) · {('순위 ' + str(hero['rank']) + '위') if hero['rank'] is not None else '순위 없음'} · "
                  f"{'경향' if hb['weak'] else '습관'} {', '.join(i['name'] for i in hb['items']) or '없음'} · "
                  f"{time.time() - t:.1f}s" + (f" · LLM 문장 {kept}개 유지" if kept else ""))
    elif cmd == "comments":
        comments(store, force="--force" in argv)
    elif cmd == "analyze":
        res = analyze_ledger(open(argv[1], "rb").read(), store)
        out = argv[1] + ".result.json"
        open(out, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
        print(out)
    elif cmd == "trim":
        if not isinstance(store, SupabaseStore) or len(argv) < 2:
            sys.exit("사용법: SUPABASE_URL·SUPABASE_SECRET_KEY 설정 후  python -m service.cli trim 2026-12-03")
        trim(store, LocalStore(), argv[1])
    elif cmd in ("status", "pull"):
        if not isinstance(store, SupabaseStore):
            sys.exit("SUPABASE_URL, SUPABASE_SECRET_KEY 를 먼저 설정하세요")
        sync(store, LocalStore(), pull=cmd == "pull")
    else:
        sys.exit(__doc__)


def comments(store, force: bool = False):
    """시연 계좌 결과의 경향마다·종목마다 '차트 분석' 문구를 로컬 LLM으로 만든다 (이미 같은 사례 문장이 있으면 건너뜀)"""
    import os
    import urllib.request
    os.environ.setdefault("CHART_LLM_URL", "http://localhost:11434/v1")
    cfg = llm_config()
    try:
        urllib.request.urlopen(cfg["url"] + "/models", timeout=5).read()
    except Exception as e:
        sys.exit(f"로컬 LLM에 연결하지 못했어요 ({cfg['url']}): {e}\n"
                 f"  Ollama를 켜고 모델을 받아 두세요:  ollama pull {cfg['model']}")
    print(f"모델 {cfg['model']} @ {cfg['url']}")
    rows = store.sample_analyses()
    if not rows:
        sys.exit("시연 계좌 결과가 없어요. python -m service.cli samples 먼저")
    for row in rows:
        print(f"[{row.get('broker') or row['sample_key']}]")
        fill_comments(row["result"]["habits"], cfg, budget=0, force=force, log=print)
        store.save_analysis({k: row[k] for k in ("sample_key", "broker", "label", "asof", "result") if k in row})


def sync(sb: SupabaseStore, local: LocalStore, pull: bool):
    print("스냅샷 기준일:", ", ".join(sb.snapshot_dates()) or "없음")
    for a in sb.sample_analyses():
        print(f"  시연 계좌 {a['sample_key']}: 기준일 {a['asof']}")
    for raw, folder in ((False, "prices"), (True, "prices_raw")):
        codes = sb.list_prices(raw)
        remote = {}
        with ThreadPoolExecutor(max_workers=16) as ex:          # 종목마다 파일을 받아 마지막 날짜 확인
            for c, df in ex.map(lambda c: (c, sb.prices([c], raw).get(c)), codes):
                if df is not None:
                    remote[c] = df
        loc = local.prices(list(remote), raw)
        last = Counter(df.index[-1].strftime("%Y-%m-%d") for df in remote.values())
        diff = [c for c, df in remote.items() if c not in loc or len(loc[c]) != len(df)
                or loc[c].index[-1] != df.index[-1] or loc[c].index[0] != df.index[0]
                or (loc[c]["close"].to_numpy() != df["close"].to_numpy()).any()]
        print(f"[{folder}] Supabase {len(remote)}종목 · 마지막 날짜별 종목 수: "
              + ", ".join(f"{d} {n}개" for d, n in sorted(last.items(), reverse=True)[:5]))
        print(f"  PC와 다른 종목 {len(diff)}개" + (f": {', '.join(diff[:15])}{' …' if len(diff) > 15 else ''}" if diff else " (같음)"))
        for c in diff[:5]:
            r, l = remote[c], loc.get(c)
            print(f"    {c}: Supabase {r.index[0]:%Y-%m-%d}~{r.index[-1]:%Y-%m-%d} ({len(r)}일) / "
                  + (f"PC {l.index[0]:%Y-%m-%d}~{l.index[-1]:%Y-%m-%d} ({len(l)}일)" if l is not None else "PC 없음"))
        if pull and diff:
            d = local.data / folder
            d.mkdir(exist_ok=True)
            for c in diff:
                remote[c].to_csv(d / f"{c}.csv", index_label="date", date_format="%Y-%m-%d")
            print(f"  → PC {folder} 에 {len(diff)}개 덮어씀 (git status 로 확인 후 커밋)")



def trim(sb: SupabaseStore, local: LocalStore, last: str):
    """last 날짜 뒤의 시세 줄을 지운다 (Supabase Storage + PC data/prices, data/prices_raw)"""
    import pandas as pd
    cut = pd.Timestamp(last)
    for raw, folder in ((False, "prices"), (True, "prices_raw")):
        codes = sb.list_prices(raw)

        def one(c):
            df = sb.prices([c], raw).get(c)
            if df is not None and (df.index > cut).any():
                sb.put_prices(c, df[df.index <= cut], raw)
                return 1
            return 0

        with ThreadPoolExecutor(max_workers=12) as ex:
            n_sb = sum(ex.map(one, codes))
        n_pc = 0
        for f in sorted((local.data / folder).glob("*.csv")):
            df = pd.read_csv(f, index_col="date", parse_dates=True)
            if (df.index > cut).any():
                df[df.index <= cut].to_csv(f, index_label="date", date_format="%Y-%m-%d")
                n_pc += 1
        print(f"[{folder}] {last} 뒤 줄 삭제: Supabase {n_sb}개 · PC {n_pc}개")


if __name__ == "__main__":
    main(sys.argv[1:])
