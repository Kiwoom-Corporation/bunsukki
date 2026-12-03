"""
전체 설정값을 한곳에 모아 둔 파일.

임계값(threshold)을 코드 곳곳에 하드코딩하면 나중에 "왜 5%야?"라는 질문에
답하기도, 바꾸기도 어려워진다. 숫자는 전부 여기서만 바꾼다.
"""
from dataclasses import dataclass, field
from pathlib import Path

# 프로젝트 루트 = 이 파일의 두 단계 위
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PRICE_DIR = DATA_DIR / "prices"          # 종목별 일봉 CSV 캐시 (유사차트 추천도 같은 캐시를 씀)
REPORT_DIR = ROOT / "reports"


@dataclass(frozen=True)
class Period:
    # 지표(60일 이평 등) 계산용으로 시뮬레이션 시작 전 데이터를 더 받아 둔다 (lookback)
    data_start: str = "20200801"
    sim_start: str = "20210104"          # 약 6년: 종목 하나당 매매 건수가 충분해야 검정력이 생김
    sim_end: str = "20261130"


@dataclass(frozen=True)
class HabitThresholds:
    # ---- 매수 습관 ----
    chase_daily_jump: float = 0.05       # 추격매수: 전일 등락률 +5% 이상
    knife_5d_drop: float = -0.10         # 떨어지는 칼날: 직전 5일 누적 -10% 이하
    avg_down_loss: float = -0.05         # 물타기: 보유 중 평가손익 -5% 이하에서 추가매수
    golden_cross_window: int = 3         # 골든크로스: 최근 3거래일 안에 5일선이 20일선 상향 돌파
    breakout_lookback: int = 60          # 신고가 매수: 직전 60일 최고가 갱신
    # ---- 매도 습관 ----
    early_profit_low: float = 0.0        # 조급한 익절: 수익률 0% ~ +10% 구간에서 유독 자주 매도
    early_profit_high: float = 0.10      #  (봇 실험으로 선택: 0~5%보다 목표가 크기에 덜 민감, 오탐 0)
    deep_loss: float = -0.10             # 손절 지연: -10% 이하 손실 구간에서 유독 안 팜


@dataclass(frozen=True)
class PerfConfig:
    horizon: int = 20                    # 성과 비교: 매수·매도 후 N거래일 뒤 수익률


@dataclass(frozen=True)
class StatConfig:
    alpha: float = 0.05                  # 유의수준
    min_events: int = 10                 # 이벤트(매수·매도)가 이보다 적으면 '판단 보류'
    min_lift: float = 1.5                # 통계적으로 유의해도 효과가 너무 작으면 습관이라 부르지 않음


@dataclass(frozen=True)
class Universe:
    index_code: str = "1028"             # KRX 지수코드: 코스피200
    top_n: int = 30                      # 시가총액 상위 N종목


@dataclass
class Settings:
    period: Period = field(default_factory=Period)
    th: HabitThresholds = field(default_factory=HabitThresholds)
    stat: StatConfig = field(default_factory=StatConfig)
    perf: PerfConfig = field(default_factory=PerfConfig)
    universe: Universe = field(default_factory=Universe)


SETTINGS = Settings()
