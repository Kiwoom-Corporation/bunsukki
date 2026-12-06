"""
검증 리포트(마크다운 + PNG 차트) 생성.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd

from tools.bots import BOTS
from habit_analysis import HABIT_BY_ID, HABITS, SETTINGS, add_indicators


def _set_korean_font():
    for name in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR"]:
        if any(f.name == name for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False


def plot_matrix(matrix: pd.DataFrame, path: Path) -> None:
    _set_korean_font()
    bot_names = {b.key: b.name for b in BOTS}
    fig, ax = plt.subplots(figsize=(15, 7))
    im = ax.imshow(matrix.values, cmap="Blues", vmin=0, vmax=1)
    labels = [h + "\n" + HABIT_BY_ID[h].name.replace(" ", "\n", 1) for h in matrix.columns]
    ax.set_xticks(range(matrix.shape[1]), labels, fontsize=8)
    ax.set_yticks(range(matrix.shape[0]), [bot_names[b] for b in matrix.index])
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix.values[i, j]
            ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=9,
                    color="white" if v > 0.6 else "#333")
    ax.set_title("봇별 습관 탐지율 (대각선이 진해야 정상)")
    fig.colorbar(im, ax=ax, fraction=0.03)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_trades(prices: pd.DataFrame, trades: pd.DataFrame, title: str, path: Path,
                start=None, end=None) -> None:
    """종가 + 5/20일선 + 매수(▲)/매도(▼) 표시."""
    _set_korean_font()
    ind = add_indicators(prices).loc[start:end]
    tr = trades.copy()
    tr["date"] = pd.to_datetime(tr["datetime"]).dt.normalize()
    tr = tr[(tr["date"] >= ind.index[0]) & (tr["date"] <= ind.index[-1])]
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(ind.index, ind["close"], color="#333", lw=1, label="종가")
    ax.plot(ind.index, ind["ma5"], color="#e8833a", lw=0.8, alpha=0.8, label="5일선")
    ax.plot(ind.index, ind["ma20"], color="#3a7be8", lw=0.8, alpha=0.8, label="20일선")
    b, s = tr[tr["side"] == "매수"], tr[tr["side"] == "매도"]
    ax.scatter(b["date"], b["price"], marker="^", color="#d62728", s=40, zorder=3, label="매수")
    ax.scatter(s["date"], s["price"], marker="v", color="#1f77b4", s=40, zorder=3, label="매도")
    ax.set_title(title)
    ax.legend(loc="upper left", fontsize=8, ncol=5)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


def plot_recall_by_n(by_n: pd.DataFrame, path: Path) -> None:
    _set_korean_font()
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for bot, g in by_n.groupby("bot", sort=False):
        g = g.dropna(subset=["rate"])
        g = g[g["cases"] >= 5]                       # 사례가 너무 적은 점은 그리지 않음
        style = dict(ls="--", color="#999") if "랜덤" in bot else {}
        ax.plot(g["min_n"], g["rate"], marker="o", label=bot, **style)
    ax.set_xlabel("판정에 쓰인 매매 횟수 (이상)")
    ax.set_ylabel("'습관' 판정 비율")
    ax.set_ylim(-0.03, 1.03)
    ax.set_xticks(sorted(by_n["min_n"].unique()))
    ax.set_title("매매 횟수별 탐지율 (랜덤 봇은 오탐률)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _pct(x):
    return "-" if pd.isna(x) else f"{x:.0%}"


def write_report(summary: dict, runs: pd.DataFrame, out_dir: Path, source: str,
                 universe: pd.DataFrame, example_png: str | None = None) -> Path:
    from tools.bots import ACTIVITIES, HABIT_SHARE
    out_dir.mkdir(parents=True, exist_ok=True)
    for act, m in summary["matrices"].items():
        plot_matrix(m, out_dir / f"detection_matrix_{act}.png")
    plot_recall_by_n(summary["by_n"], out_dir / "recall_by_n.png")
    runs.to_csv(out_dir / "runs.csv", index=False, encoding="utf-8-sig")

    P, S = SETTINGS.period, SETTINGS.stat

    bots_tbl = pd.DataFrame([{"봇": b.name, "참고한 봇 유형": b.archetype,
                              "심은 습관": f"{b.target} {HABIT_BY_ID[b.target].name}" if b.target else "-",
                              "봇 반응 임계값": f"{b.t_range[0]:.0%}~{b.t_range[1]:.0%} 중 무작위" if b.t_range else "-",
                              "분석기 기준": f"{b.analyzer_t:.0%}" if b.analyzer_t else "-"} for b in BOTS])

    bn = summary["by_n"].copy()
    bn["cell"] = [f"{_pct(r)} ({c})" for r, c in zip(bn["rate"], bn["cases"])]
    bn_tbl = bn.pivot(index="bot", columns="min_n", values="cell").reindex([b.name for b in BOTS])
    bn_tbl.columns = [f"{c}회 이상" for c in bn_tbl.columns]
    bn_tbl = bn_tbl.reset_index().rename(columns={"bot": "봇"})

    th = summary["by_threshold"].copy()
    th["rate"] = th["rate"].map(_pct)
    th = th.rename(columns={"bot": "봇", "analyzer": "분석기 기준", "bot_threshold": "봇 임계값",
                            "cases": "사례", "rate": "탐지율"})

    ac = summary["by_activity"].copy()
    ac["rate"] = ac["rate"].map(_pct)
    ac["hold"] = ac["hold"].map(_pct)
    ac["median_n"] = ac["median_n"].round(0).astype(int)
    ac = ac.rename(columns={"bot": "봇", "activity": "빈도", "median_n": "판정 매매 횟수(중앙값)",
                            "rate": "탐지율(랜덤은 오탐)", "hold": "보류"})

    habit_tbl = pd.DataFrame([{"ID": h.id, "습관": h.name, "구분": "매수" if h.side == "buy" else "매도",
                               "정의": h.desc} for h in HABITS])

    warn = ""
    if source == "synthetic":
        warn = ("\n> ⚠️ **합성 시세로 만든 개발용 리포트입니다.** 발표에는 "
                "`python scripts/01_download_prices.py` 로 실제 시세를 받은 뒤 다시 생성한 리포트를 쓰세요.\n")
    act_desc = " / ".join(f"{a.name}: 진입 {a.p_entry:.0%}·청산 {a.p_exit:.0%}/일, 분할매도 {a.p_partial:.0%}"
                          for a in ACTIVITIES.values())

    md = f"""# 매매 습관 분석기 검증 리포트
{warn}
- 생성: {datetime.now():%Y-%m-%d %H:%M}
- 시세: {"pykrx 수정주가 일봉 (코스피200 시가총액 상위)" if source == "pykrx" else "합성 시세(GBM)"} {summary['n_stocks']}종목
- 기간: {P.sim_start} ~ {P.sim_end} (지표 계산용 과거 데이터 {P.data_start}부터)
- 봇 {len(BOTS)}종 × 종목 {summary['n_stocks']}개 × 매매 빈도 {len(ACTIVITIES)}종 × 분석 구간 4종(최근 1·2·3년, 전체) = 분석 {summary['n_analyses']}회
- 봇 매매 구성: 포지션마다 습관 {HABIT_SHARE:.0%} / 랜덤 {1 - HABIT_SHARE:.0%}로 추첨
- 매매 빈도: {act_desc}

## 핵심 결과 (전체 구간 기준)

| 지표 | 값 | 의미 |
|---|---|---|
| 전체 재현율 | **{summary['overall_recall']:.1%}** | 습관 봇에 심은 습관을 찾아낸 비율 |
| 랜덤 봇 오탐률 (종목 단위) | **{summary['fpr_any']:.1%}** | 습관 없는 봇에서 습관을 하나라도 잘못 잡은 비율 |
| 랜덤 봇 오탐률 (검정 단위) | {summary['fpr_test']:.2%} | 개별 습관 판정 중 잘못 잡은 비율 |

## 사용한 봇

{_md_table(bots_tbl)}

봇은 사람마다 기준이 다른 현실을 흉내 내려고 반응 임계값을 범위 안에서 무작위로 정하고,
분석기는 고정 기준으로 판정한다.

## 매매 횟수별 탐지율

괄호 안은 해당하는 분석 사례 수. 랜덤 봇 행은 '습관'으로 잘못 판정한 비율(오탐률)이다.

{_md_table(bn_tbl)}

![매매 횟수별 탐지율](recall_by_n.png)

## 봇 임계값별 탐지율

{_md_table(th)}

## 매매 빈도별 비교 (매도 횟수 늘리기 실험)

{_md_table(ac)}

## 탐지율 행렬

| 기본 빈도 | 고빈도 (분할매도 포함) |
|---|---|
| ![기본](detection_matrix_base.png) | ![고빈도](detection_matrix_high.png) |

대각선(심은 습관)이 진하고 나머지가 옅어야 정상이다. 대각선 밖에서 잡히는 것 중
추격매수→신고가 돌파, 물타기→떨어지는 칼날은 조건이 원래 겹쳐서 생기는 동반 탐지다.
특히 추격매수(B1, 전일 종가 대비 +5%)와 장대양봉 직후 매수(B8, 전일 몸통 +4%)는 대부분 같은 날을 가리켜서
서로의 봇에서 함께 잡힌다. 둘이 동시에 뜨면 같은 습관으로 읽어야 한다.
{f"""
## 예시: 실제 차트 위의 봇 매매

![예시 차트]({example_png})
""" if example_png else ''}
## 습관 정의

{_md_table(habit_tbl)}

## 판정 방법

1. 체결 내역을 종목·거래일별 보유 타임라인으로 바꾸고, 포지션(0주→보유→0주)마다 **첫 매수·첫 매도**만 습관 판정에 쓴다.
   물타기는 추가매수를 센다. 수익률 계산(매매 한 건)은 FIFO로 짝짓는다.
2. 매수 습관은 **매수 전까지의 차트**, 매도 습관은 **매수~첫 매도 사이의 차트**만 본다. 모든 조건은 전일 종가 기준이다.
3. 기준선도 같은 구간에서 구한다. 매수: 그 종목의 분석 기간 안 거래일 중 조건일 비율 / 물타기: 그 종목 보유일 전체 중 조건일 비율 /
   매도: 매수~첫 매도 사이 보유일들 중 조건일 비율. 종목마다 기준선이 달라 관측 개수는 포아송 이항분포를 따른다.
4. 판정: 이벤트 {S.min_events}건 이상, p값 < {S.alpha}/{len(HABITS)} (본페로니 보정), lift ≥ {S.min_lift} 또는 오즈비 ≥ {S.min_odds_ratio} (안 하는 습관은 그 역수 이하).

## 한계

- 봇은 종목 1개만 매매한다. 실제 사용자는 여러 종목을 합쳐 판정하므로 매매 횟수가 더 많다.
- '안 하는 습관'(손절 지연, 데드크로스 버티기)과 조급한 익절은 매도 쪽 습관이라 매수 습관보다 탐지율이 낮다.
- 유니버스는 현재 시점 코스피200 구성종목이라 생존편향이 있다.
- 매도 습관의 기준선은 '보유일마다 매도 확률이 같다'는 가정을 쓴다.
- 조급한 익절의 구간(0~+10%)은 이 봇 실험을 보고 고른 값이라, 같은 데이터로 매긴 점수는 다소 낙관적일 수 있다.
- 새로 넣은 매수 봇(정배열·역배열·장대봉)은 조건이 맞을 때만 사는 단순한 봇이라 재현율이 높게 나온다. 실제 사람의 매매는 이보다 흐릿하다.
- 습관 비율(현재 {HABIT_SHARE:.0%})을 낮추면 재현율이 내려간다. 특히 매도 습관이 민감하다.
"""
    path = out_dir / "validation_report.md"
    path.write_text(md, encoding="utf-8")
    return path
