"""
시세 데이터 계층 (Data Access Layer).

- 유니버스: 코스피200 구성종목 중 시가총액 상위 N개
- 일봉: pykrx에서 받아 data/prices/{종목코드}.csv 로 캐시
- 이후 '비슷한 차트 종목 추천' 기능도 이 모듈의 load_prices()/load_all()만 쓰면 되도록
  컬럼 이름과 저장 형식을 고정해 둔다 (date, open, high, low, close, volume).

합성 시세(synthetic)는 '네트워크가 안 될 때 코드가 돌아가는지' 확인하는 개발용이다.
검증 리포트 숫자는 반드시 실제 시세(pykrx)로 다시 뽑아야 한다.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .config import PRICE_DIR, SETTINGS

COLUMNS = ["open", "high", "low", "close", "volume"]
_PYKRX_RENAME = {"시가": "open", "고가": "high", "저가": "low", "종가": "close", "거래량": "volume"}


# ---------------------------------------------------------------- KRX 로그인
def krx_login_ready() -> bool:
    """pykrx는 KRX 정보데이터시스템 로그인 정보를 KRX_ID / KRX_PW 환경 변수에서 읽는다."""
    return bool(os.getenv("KRX_ID")) and bool(os.getenv("KRX_PW"))


KRX_LOGIN_HELP = """KRX 로그인 정보가 없습니다. data.krx.co.kr 회원가입 후 PowerShell에서:
    $env:KRX_ID = "아이디"
    $env:KRX_PW = "비밀번호"
를 입력하고 같은 창에서 다시 실행하세요. (이 설정은 지금 창에서만 유지됩니다)"""


# ---------------------------------------------------------------- 유니버스
def get_universe(base_date: str | None = None, top_n: int | None = None) -> pd.DataFrame:
    """코스피200 구성종목 중 시가총액 상위 top_n개. 컬럼: code, name, market_cap"""
    from pykrx import stock  # 네트워크가 필요한 import는 함수 안에서 (테스트 시 불필요한 의존 방지)

    top_n = top_n or SETTINGS.universe.top_n
    base_date = base_date or stock.get_nearest_business_day_in_a_week()

    try:
        members = stock.get_index_portfolio_deposit_file(SETTINGS.universe.index_code, base_date)
        caps = stock.get_market_cap(base_date, market="KOSPI")
    except Exception as e:  # KRX 빈 응답 → pandas 내부 에러로 터지므로 원인을 알 수 있게 감싼다
        raise RuntimeError(f"KRX 유니버스 조회 실패 (기준일 {base_date}): {type(e).__name__}: {e}") from e
    if len(members) == 0 or caps.empty:
        raise RuntimeError(f"KRX가 빈 데이터를 돌려줬습니다 (기준일 {base_date}). 로그인 또는 휴장일 여부를 확인하세요.")
    caps = caps.loc[caps.index.intersection(members), ["시가총액"]]
    caps = caps.sort_values("시가총액", ascending=False).head(top_n)

    out = pd.DataFrame({
        "code": caps.index,
        "name": [stock.get_market_ticker_name(c) for c in caps.index],
        "market_cap": caps["시가총액"].values,
    })
    out.attrs["base_date"] = base_date
    return out


def save_universe(df: pd.DataFrame, path: Path | None = None) -> Path:
    path = path or PRICE_DIR.parent / "universe.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def load_universe(path: Path | None = None) -> pd.DataFrame:
    path = path or PRICE_DIR.parent / "universe.csv"
    return pd.read_csv(path, dtype={"code": str})


# ---------------------------------------------------------------- 일봉
def download_prices(code: str, start: str, end: str) -> pd.DataFrame:
    """pykrx 수정주가 일봉. 액면분할 등이 반영된 가격이어야 차트 패턴이 왜곡되지 않는다."""
    from pykrx import stock

    raw = stock.get_market_ohlcv(start, end, code, adjusted=True)
    df = raw.rename(columns=_PYKRX_RENAME)[COLUMNS].copy()
    df.index = pd.to_datetime(df.index)
    df.index.name = "date"
    df = df[df["volume"] > 0]          # 거래정지일 제거
    return df.astype({"volume": "int64"})


def cache_path(code: str) -> Path:
    return PRICE_DIR / f"{code}.csv"


def save_prices(code: str, df: pd.DataFrame) -> None:
    PRICE_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_path(code))


def load_prices(code: str) -> pd.DataFrame:
    df = pd.read_csv(cache_path(code), index_col="date", parse_dates=True)
    return df[COLUMNS]


def load_all(codes) -> dict[str, pd.DataFrame]:
    return {c: load_prices(c) for c in codes if cache_path(c).exists()}


def download_universe(universe: pd.DataFrame, start: str, end: str, sleep: float = 0.5,
                      refresh: bool = False) -> list[str]:
    """
    유니버스 전 종목 다운로드 → 캐시. KRX 서버 부담을 줄이려고 요청 사이에 쉬어 준다.
    이미 받은 종목은 건너뛴다(refresh=True면 다시 받음). 한 번 다 받아 두면 이후 검증·시연은 오프라인으로 된다.
    """
    failed = []
    for row in universe.itertuples():
        if not refresh and cache_path(row.code).exists():
            print(f"  - {row.code} {row.name} (캐시 있음, 건너뜀)")
            continue
        try:
            df = download_prices(row.code, start, end)
            if df.empty:
                raise RuntimeError("빈 데이터")
            save_prices(row.code, df)
            print(f"  ✓ {row.code} {row.name} ({len(df)}일)")
        except Exception as e:  # 한 종목 실패로 전체가 멈추지 않게
            print(f"  ✗ {row.code} {row.name}: {type(e).__name__}: {e}")
            failed.append(row.code)
        time.sleep(sleep)
    return failed


# ---------------------------------------------------------------- 합성 시세 (개발용)
def synthetic_prices(code: str, start: str, end: str, seed: int | None = None) -> pd.DataFrame:
    """
    기하 브라운 운동(GBM) + 변동성 국면 전환 + 가끔 점프.
    급등·급락·추세가 섞여야 습관 규칙이 발동하므로 단순 랜덤워크보다 조금 거칠게 만든다.
    """
    rng = np.random.default_rng(seed if seed is not None else int(code) % (2**32))
    dates = pd.bdate_range(pd.to_datetime(start), pd.to_datetime(end))
    n = len(dates)

    vol = np.where(rng.random(n) < 0.5, 0.015, 0.028)
    vol = pd.Series(vol).rolling(20, min_periods=1).mean().to_numpy()   # 국면이 며칠씩 유지되도록
    # 대형주 수준의 6년 성과(대략 -60%~+200%)가 나오도록 추세를 약하게, 변동성 손실(vol²/2)은 보정
    drift = rng.normal(0.0002, 0.0004) + 0.001 * np.sin(np.arange(n) / rng.uniform(40, 90)) + vol ** 2 / 2
    ret = drift + vol * rng.standard_normal(n)
    jumps = rng.random(n) < 0.02
    ret[jumps] += rng.choice([-1, 1], jumps.sum()) * rng.uniform(0.05, 0.12, jumps.sum())
    ret = np.clip(ret, -0.29, 0.29)    # 한국 가격제한폭 ±30%

    close = 50_000 * np.exp(np.cumsum(ret))
    open_ = close / np.exp(ret) * np.exp(rng.normal(0, 0.004, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.008, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.008, n)))
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close,
                       "volume": rng.integers(100_000, 5_000_000, n)}, index=dates)
    df.index.name = "date"
    return df.round({"open": 0, "high": 0, "low": 0, "close": 0})


def synthetic_universe(top_n: int | None = None) -> pd.DataFrame:
    top_n = top_n or SETTINGS.universe.top_n
    codes = [f"{900000 + i:06d}" for i in range(top_n)]
    return pd.DataFrame({"code": codes, "name": [f"합성종목{i:02d}" for i in range(top_n)],
                         "market_cap": np.arange(top_n, 0, -1)})
