"""
체결 내역(마이데이터) → 분석에 쓰는 두 가지 구조로 변환.

1) round_trips_fifo(): 선입선출(FIFO)로 매수 로트와 매도를 짝지은 '매매 한 건' 목록
   → 보유기간, 건별 수익률, 차트에 매수·매도 화살표 그리기에 사용
2) position_timeline(): 종목별·거래일별 보유 상태 (그날 장 시작 시점의 보유수량, 평단가)
   → 습관 판정에 사용. 사용자가 실제로 보는 수익률은 '평단가 기준'이므로
     "지금 -10%인데 안 판다" 같은 판단은 평단가 기준으로 본다.

입력 스키마 (마이데이터에서 받는 값 + 추가로 꼭 필요한 값)
    code      종목코드 6자리   ← 추가 필요 (종목명은 바뀌거나 겹침)
    name      종목명
    datetime  체결일시          ← 추가 필요 (없으면 차트 위에 올릴 수 없음)
    side      매수/매도         ← 추가 필요
    qty       거래수량
    price     거래단가
    amount    거래금액 (= qty*price, 검증용)
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import pandas as pd

_SIDE_MAP = {"매수": "BUY", "매도": "SELL", "BUY": "BUY", "SELL": "SELL", "B": "BUY", "S": "SELL"}


def normalize_trades(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["code"] = out["code"].astype(str).str.zfill(6)
    out["datetime"] = pd.to_datetime(out["datetime"])
    out["date"] = out["datetime"].dt.normalize()
    out["side"] = out["side"].map(lambda s: _SIDE_MAP[str(s).strip().upper()] if str(s).strip().upper() in _SIDE_MAP
                                  else _SIDE_MAP[str(s).strip()])
    out["qty"] = out["qty"].astype(int)
    out["price"] = out["price"].astype(float)
    if "amount" not in out:
        out["amount"] = out["qty"] * out["price"]
    return out.sort_values(["datetime", "side"]).reset_index(drop=True)


# ---------------------------------------------------------------- FIFO
@dataclass
class RoundTrip:
    code: str
    buy_date: pd.Timestamp
    sell_date: pd.Timestamp
    qty: int
    buy_price: float
    sell_price: float

    @property
    def ret(self) -> float:
        return self.sell_price / self.buy_price - 1

    @property
    def holding_days(self) -> int:
        return (self.sell_date - self.buy_date).days


def round_trips_fifo(trades: pd.DataFrame) -> tuple[list[RoundTrip], dict[str, list[list]]]:
    """
    종목마다 큐(deque)를 하나씩 둔다.
      매수 → 큐 뒤에 로트 [날짜, 남은수량, 단가] 추가
      매도 → 큐 앞(가장 오래된 로트)부터 꺼내며 수량을 소진
    반환: (라운드트립 목록, 아직 안 팔린 미청산 로트)
    """
    queues: dict[str, deque] = {}
    trips: list[RoundTrip] = []
    for t in normalize_trades(trades).itertuples():
        q = queues.setdefault(t.code, deque())
        if t.side == "BUY":
            q.append([t.date, t.qty, t.price])
            continue
        remaining = t.qty
        while remaining > 0:
            if not q:
                raise ValueError(f"{t.code} {t.date.date()}: 보유수량보다 많이 매도함 (공매도 또는 입력 누락)")
            lot = q[0]
            take = min(remaining, lot[1])
            trips.append(RoundTrip(t.code, lot[0], t.date, take, lot[2], t.price))
            lot[1] -= take
            remaining -= take
            if lot[1] == 0:
                q.popleft()
    open_lots = {c: [list(l) for l in q] for c, q in queues.items() if q}
    return trips, open_lots


def trips_to_frame(trips: list[RoundTrip]) -> pd.DataFrame:
    return pd.DataFrame([{**t.__dict__, "ret": t.ret, "holding_days": t.holding_days} for t in trips])


# ---------------------------------------------------------------- 보유 타임라인
def position_timeline(trades: pd.DataFrame, trading_days: pd.DatetimeIndex, code: str) -> pd.DataFrame:
    """
    거래일별로 '그날 장 시작 시점'의 상태를 만든다. 그날의 판단은 전날까지의 정보로만 해야
    미래 참조(look-ahead)가 없기 때문이다.

    컬럼
      qty_start   그날 시작 시 보유수량
      avg_start   그날 시작 시 평단가 (보유 없으면 NaN)
      n_buy       그날 매수 체결 건수
      n_sell      그날 매도 체결 건수
    """
    tr = normalize_trades(trades)
    tr = tr[tr["code"] == code]
    off_days = set(tr["date"]) - set(trading_days)
    if off_days:
        raise ValueError(f"{code}: 거래일이 아닌 체결일 {sorted(d.date() for d in off_days)}")

    by_day = {d: g for d, g in tr.groupby("date")}
    qty, cost = 0, 0.0   # cost = 보유분 총 매입금액 (평균단가법)
    rows = []
    for d in trading_days:
        qty_start = qty
        avg = cost / qty if qty else float("nan")
        g = by_day.get(d)
        n_buy = n_sell = 0
        if g is not None:
            for t in g.itertuples():
                if t.side == "BUY":
                    qty += t.qty
                    cost += t.qty * t.price
                    n_buy += 1
                else:
                    if t.qty > qty:
                        raise ValueError(f"{code} {d.date()}: 보유수량보다 많이 매도함")
                    cost -= cost / qty * t.qty    # 평균단가법: 팔아도 평단가는 그대로
                    qty -= t.qty
                    n_sell += 1
        rows.append((d, qty_start, avg, n_buy, n_sell, qty))
    df = pd.DataFrame(rows, columns=["date", "qty_start", "avg_start", "n_buy", "n_sell", "qty_end"])
    return df.set_index("date")
