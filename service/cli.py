"""
서비스 명령 (PC 로컬 파일 또는 SUPABASE_URL 이 있으면 Supabase)

    python -m service.cli snapshot            코스피200 스냅샷 계산·저장
    python -m service.cli samples             시연용 원장 3개 분석·저장 (snapshot 먼저)
    python -m service.cli analyze 원장.xlsx    원장 하나 분석 → 결과 JSON 경로 출력
"""
import json
import sys
import time

from .pipeline import analyze_ledger, build_snapshot
from .store import SAMPLES, get_store


def main(argv):
    store = get_store()
    cmd = argv[0] if argv else "samples"
    if cmd == "snapshot":
        t = time.time()
        snap = build_snapshot(store, argv[1] if len(argv) > 1 else None)
        store.save_snapshot(snap)
        print(f"스냅샷 {snap['asof']} · 후보 {len(snap['candidates'])}종목 · {time.time() - t:.1f}s")
        print("  순위:", " > ".join(f"{r['character']} {r['ret']:+.2f}%" for r in snap["ranking"]))
    elif cmd == "samples":
        snap = store.latest_snapshot()
        for key, s in SAMPLES.items():
            t = time.time()
            res = analyze_ledger(store.ledger(key), store, snap, broker=s["broker"], label=s["label"],
                                 masked=s["masked"])
            store.save_analysis({"sample_key": key, "broker": s["broker"], "label": s["label"],
                                 "asof": res["asof"], "result": res})
            hero, hb = res["hero"]["type"], res["habits"]
            print(f"{s['broker']}: {hero['character']}({hero['name']}, {hero['share']}%) · 순위 {hero['rank']}위 · "
                  f"{'경향' if hb['weak'] else '습관'} {', '.join(i['name'] for i in hb['items']) or '없음'} · "
                  f"{time.time() - t:.1f}s")
    elif cmd == "analyze":
        res = analyze_ledger(open(argv[1], "rb").read(), store)
        out = argv[1] + ".result.json"
        open(out, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
        print(out)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
