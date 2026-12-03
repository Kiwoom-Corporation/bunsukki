"""
실제 거래원장(엑셀) → 분석기 입력 형식(code, name, datetime, side, qty, price, amount)으로 변환.

원장 형식 (팀원 데이터 기준)
    거래일자 | 종목명 | 매수/매도 | 수량 | 단가 | 거래금액 | 정산금액
- 헤더가 몇 번째 줄에 있든 '거래일자'가 있는 줄을 찾아 읽는다.
- 종목코드가 없어서 종목명 → 코드 매핑이 필요하다.
  data/universe.csv(시총 상위 30) + data/name_code.csv(그 외 종목)에서 찾는다.
  name_code.csv의 코드는 키움 종목 마스터에서 정확한 이름으로 확인한 값이다.
- 거래일자만 있고 시각이 없으므로 일봉 분석만 한다. 같은 날 매수·매도가 있으면 매수를 먼저 처리한다.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import DATA_DIR

NAME_CODE_CSV = DATA_DIR / "name_code.csv"


def name_to_code_map() -> dict[str, str]:
    m = {}
    for path in [DATA_DIR / "universe.csv", NAME_CODE_CSV]:
        if path.exists():
            df = pd.read_csv(path, dtype={"code": str})
            m.update({str(n).strip(): str(c).zfill(6) for n, c in zip(df["name"], df["code"])})
    return m


def read_ledger(path: str | Path, sheet: str | int = 0) -> pd.DataFrame:
    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    hdr = next(i for i, row in raw.iterrows() if "거래일자" in row.astype(str).str.strip().tolist())
    df = pd.read_excel(path, sheet_name=sheet, header=hdr)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(subset=["종목명", "매수/매도"])
    df = df[df["매수/매도"].astype(str).str.strip().isin(["매수", "매도"])]

    names = df["종목명"].astype(str).str.strip()
    mapping = name_to_code_map()
    unknown = sorted(set(names) - set(mapping))
    if unknown:
        raise KeyError(f"종목코드를 모르는 종목: {unknown} → {NAME_CODE_CSV} 에 name,code 를 추가하세요.")

    out = pd.DataFrame({
        "code": names.map(mapping),
        "name": names,
        "datetime": pd.to_datetime(df["거래일자"]).dt.normalize() + pd.Timedelta(hours=10),
        "side": df["매수/매도"].astype(str).str.strip(),
        "qty": df["수량"].astype(int),
        "price": df["단가"].astype(float),
        "amount": df["거래금액"].astype(float),
    })
    # 같은 날 매수→매도 순으로 정렬 (시각 정보가 없으므로)
    out["_o"] = (out["side"] == "매도").astype(int)
    return out.sort_values(["datetime", "_o"]).drop(columns="_o").reset_index(drop=True)


def check_ledger(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame]) -> list[str]:
    """
    데이터 점검. 거래단가가 그날 저가~고가 범위 밖이면 경고
    (거래일자가 결제일이거나, 수정주가와 실제 체결가가 어긋난 경우를 잡아냄).
    """
    warns = []
    for t in trades.itertuples():
        px = prices_by_code.get(t.code)
        if px is None:
            continue
        d = pd.Timestamp(t.datetime).normalize()
        if d not in px.index:
            warns.append(f"{d.date()} {t.name}: 그날 시세 없음 (휴장일?)")
            continue
        lo, hi = px.at[d, "low"], px.at[d, "high"]
        if not (lo * 0.995 <= t.price <= hi * 1.005):
            warns.append(f"{d.date()} {t.name} {t.side} {t.price:,.0f}원: 그날 범위 {lo:,.0f}~{hi:,.0f}원 밖")
    return warns


# ---------------------------------------------------------------- 결제일 → 체결일 자동 보정
def _in_range(px: pd.DataFrame, i: int, price: float, tol: float = 0.005) -> bool:
    return px["low"].iloc[i] * (1 - tol) <= price <= px["high"].iloc[i] * (1 + tol)


def detect_date_shift(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
                      max_shift: int = 3, min_rate: float = 0.8, min_gap: float = 0.1) -> tuple[int | None, dict]:
    """
    원장의 날짜를 0~max_shift 거래일 앞으로 당겨 보며, 거래단가가 그날 저가~고가 안에 드는 비율을 센다.
    - 원장 전체에 '하나의' 이동값만 고른다. 거래마다 따로 고르면 범위가 넓은 날은 아무 날짜나 맞아서
      끼워 맞추기가 되기 때문이다. 같은 증권사 원장이면 날짜 종류(체결일/결제일)는 모두 같다.
    - 1등 비율이 min_rate 이상이고 2등보다 min_gap 이상 높을 때만 확정. 아니면 None(판단 불가).
    - 어느 날짜로 옮겨도 가격이 30% 넘게 어긋나는 거래(액면분할 등 수정주가 문제)는 투표에서 뺀다.
    반환: (이동 거래일 수 또는 None, {이동값: 맞은 비율})
    """
    def comparable(t, px, i0):
        for k in range(max_shift + 1):
            i = i0 - k
            if 0 <= i < len(px):
                mid = (px["low"].iloc[i] + px["high"].iloc[i]) / 2
                if 0.7 <= t.price / mid <= 1.3:
                    return True
        return False

    voters = []
    for t in trades.itertuples():
        px = prices_by_code.get(t.code)
        if px is None:
            continue
        i0 = px.index.searchsorted(pd.Timestamp(t.datetime).normalize())
        if comparable(t, px, i0):
            voters.append((t, px, i0))
    rates = {}
    for k in range(max_shift + 1):
        hit = tot = 0
        for t, px, i0 in voters:
            if 0 <= i0 - k < len(px):
                tot += 1
                hit += _in_range(px, i0 - k, t.price)
        rates[k] = hit / tot if tot else 0.0
    ranked = sorted(rates.items(), key=lambda x: -x[1])
    best, second = ranked[0], ranked[1] if len(ranked) > 1 else (None, 0.0)
    ok = best[1] >= min_rate and best[1] - second[1] >= min_gap
    return (best[0] if ok else None), rates


def apply_date_shift(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame], k: int) -> pd.DataFrame:
    """각 거래의 날짜를 그 종목의 실제 거래일 기준으로 k거래일 앞으로 당긴다 (주말·연휴 자동 반영)."""
    if not k:
        return trades
    out = trades.copy()
    new = []
    for t in out.itertuples():
        idx = prices_by_code[t.code].index
        i = idx.searchsorted(pd.Timestamp(t.datetime).normalize()) - k
        new.append(idx[max(i, 0)] + pd.Timedelta(hours=10))
    out["datetime"] = new
    out["_o"] = (out["side"] == "매도").astype(int)
    return out.sort_values(["datetime", "_o"]).drop(columns="_o").reset_index(drop=True)


# ---------------------------------------------------------------- 수정주가 환산
def adjust_to_adjusted_prices(trades: pd.DataFrame, prices_by_code: dict[str, pd.DataFrame],
                              lo: float = 0.67, hi: float = 1.5) -> tuple[pd.DataFrame, list[str]]:
    """
    pykrx 시세는 수정주가(액면분할 등을 과거 가격에 소급 반영)이고, 원장 체결가는 당시 실제 가격이다.
    거래단가 ÷ 그날 중간가격 비율이 크게 어긋나면(>1.5 또는 <0.67) 기업 이벤트로 보고 환산한다.
      - 비율은 분할 비율처럼 정수로 맞춘다 (5.05 → 5, 0.2 → 1/5)
      - 가격 ÷ 비율, 수량 × 비율 → 거래금액은 그대로라 수익률은 변하지 않는다
      - 거래마다 따로 판단하므로, 보유 중에 분할이 있어도 분할 전 거래만 환산된다
    """
    out = trades.copy()
    out["price"] = out["price"].astype(float)
    logs = []
    for i, t in enumerate(out.itertuples()):
        px = prices_by_code.get(t.code)
        d = pd.Timestamp(t.datetime).normalize()
        if px is None or d not in px.index:
            continue
        mid = (px.at[d, "low"] + px.at[d, "high"]) / 2
        r = t.price / mid
        if lo <= r <= hi:
            continue
        f = round(r) if r > 1 else 1 / round(1 / r)
        if f in (0, 1):
            continue
        out.iat[i, out.columns.get_loc("price")] = t.price / f
        out.iat[i, out.columns.get_loc("qty")] = int(round(t.qty * f))
        logs.append(f"{d.date()} {t.name} {t.side}: {t.price:,.0f}원×{t.qty}주 → "
                    f"{t.price / f:,.0f}원×{int(round(t.qty * f))}주 (비율 {r:.2f} → {f:g})")
    return out, logs
