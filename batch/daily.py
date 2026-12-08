"""
매일 배치 (GitHub Actions, 평일 18:00 KST). 장 마감 뒤 하루치를 반영한다.

  ① 종목 마스터 갱신 (코스피·코스닥 전 종목 이름, 코스피200 여부)
  ② 시세 갱신 → Supabase Storage prices/adj, prices/raw (받아 둔 파일에 이어 붙이기)
     대상: 코스피200 구성종목(수정주가) + 시연 원장 종목(수정주가·원주가)
     기간: 받아 둔 마지막 날 14일 전 ~ 실행일 / 처음이면 2020-08-01 ~ 실행일
  ③ 코스피200 스냅샷 (20거래일 선 · 캐릭터 포트폴리오 · 20거래일 순위)
  ④ 시연 계좌 3개 다시 분석 (순위가 매일 바뀌므로)

필요한 환경변수: SUPABASE_URL, SUPABASE_SECRET_KEY, KRX_ID, KRX_PW

    python -m batch.daily              전부
    python -m batch.daily --skip-prices   ③④만 (시세는 그대로)
"""
import argparse
import io
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from habit_analysis import KRX_LOGIN_HELP, download_prices, krx_login_ready, read_ledger  # noqa: E402
from service.cli import main as service_main  # noqa: E402
from service.store import ASOF_FREEZE, SAMPLES, SupabaseStore, normalize_name  # noqa: E402

DATA_START = "20200801"


def update_master(store: SupabaseStore, day: str) -> list[str]:
    from pykrx import stock
    k200 = set(stock.get_index_portfolio_deposit_file("1028", day))
    rows = []
    for mk in ("KOSPI", "KOSDAQ"):
        for t in stock.get_market_ticker_list(day, market=mk):
            rows.append({"code": t, "name": stock.get_market_ticker_name(t).strip(), "market": mk,
                         "kospi200": t in k200})
    store.upsert_stocks(rows)
    print(f"① 종목 {len(rows)}개 (코스피200 {len(k200)})")
    return sorted(k200)


def sample_codes(store: SupabaseStore) -> list[str]:
    """시연 원장에 나오는 종목 (코스피200 밖 종목도 시세를 이어 받아야 분석이 된다)"""
    master = store.name_to_code()
    codes = set()
    for key in SAMPLES:
        tmp = ROOT / f".ledger_{key}.xlsx"
        tmp.write_bytes(store.ledger(key))
        try:
            names = read_ledger(tmp, "거래원장", strict=False)["name"]
        finally:
            tmp.unlink(missing_ok=True)
        codes |= {master[normalize_name(n)] for n in names if normalize_name(n) in master}
    return sorted(codes)


def refresh(store: SupabaseStore, code: str, end: str, raw: bool) -> str:
    """받아 둔 시세 끝 10일 전부터 다시 받아 겹치는 구간이 같으면 이어 붙이고,
    다르면(그 사이 액면분할 등으로 수정주가 기준이 바뀜) 처음부터 다시 받는다."""
    old = store.prices([code], raw=raw).get(code)
    if old is None:
        df = download_prices(code, DATA_START, end, adjusted=not raw)
        store.put_prices(code, df, raw=raw)
        return "new"
    since = (old.index[-1] - pd.Timedelta(days=14)).strftime("%Y%m%d")
    new = download_prices(code, since, end, adjusted=not raw)
    if new.empty:
        return "same"
    # 기존 파일의 마지막 날은 비교에서 뺀다: 장중에 받았다면 그날 값은 종가가 아니라 임시 값이라
    # 다음 날 받은 최종 종가와 달라도 '수정주가 기준이 바뀌었다'는 뜻이 아니다 (새 값으로 덮어씀)
    ov = old.index[:-1].intersection(new.index)
    same = len(ov) > 0 and (abs(new.loc[ov, "close"] / old.loc[ov, "close"] - 1) < 1e-3).all()
    if same:
        df = pd.concat([old[old.index < new.index[0]], new])
        status = "append"
    else:
        df = download_prices(code, min(DATA_START, old.index[0].strftime("%Y%m%d")), end, adjusted=not raw)
        status = "full"
    store.put_prices(code, df, raw=raw)
    return status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-prices", action="store_true")
    args = ap.parse_args()
    store = SupabaseStore()
    if ASOF_FREEZE and not args.skip_prices:
        print(f"기준일 {ASOF_FREEZE} 고정 → 시세는 새로 받지 않아요 (풀려면 HERO_ASOF_FREEZE 를 빈 값으로)")
    elif not args.skip_prices:
        if not krx_login_ready():
            sys.exit(KRX_LOGIN_HELP)
        from pykrx import stock
        day = stock.get_nearest_business_day_in_a_week()
        k200 = update_master(store, day)
        extra = sample_codes(store)
        t, stats = time.time(), {}
        for i, c in enumerate(sorted(set(k200) | set(extra))):
            for raw in ((False, True) if c in extra else (False,)):
                try:
                    s = refresh(store, c, day, raw)
                except Exception as e:                       # 상장폐지 등은 건너뜀
                    s = f"fail:{type(e).__name__}"
                stats[s] = stats.get(s, 0) + 1
                time.sleep(0.3)
        print(f"② 시세 {stats} · {time.time() - t:.0f}s")
    print("③ 스냅샷")
    service_main(["snapshot"])
    print("④ 시연 계좌")
    service_main(["samples"])


if __name__ == "__main__":
    main()
