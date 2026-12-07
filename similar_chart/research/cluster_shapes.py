"""
데이터로 형 찾기: 실제 시세의 N거래일 선(chart_match 비교 구간) 수만 개를 비슷한 모양끼리 자동으로 묶는다 (k-평균 군집화).
지금 정한 10형(chart_match.SHAPES)과 얼마나 겹치는지 비교한다.

    python similar_chart/research/cluster_shapes.py            # k=10
    python similar_chart/research/cluster_shapes.py --k 12

    python similar_chart/research/cluster_shapes.py --save     # 대표 선을 형 판정용으로 저장

결과 → similar_chart/research/output/
  centroids.png     군집별 대표 선(굵은 선) + 실제 선 예시(옅은 선), 붙은 형·캐릭터
  clusters.csv      군집별 크기, 평균 구간 수익률, 평균 출렁임, 모양 묘사
  elbow.png         k(군집 수)별 군집 내 거리 합 — 몇 개로 나누는 게 자연스러운지
--save → similar_chart/data/shape_centroids.csv (chart_match 가 형 판정에 씀)

군집 → 형 이름 붙이기
  - shape_centroids.csv 가 이미 있으면: 새 군집을 기존 대표 선과 모양이 가장 비슷한 형에 1:1로 붙인다
    (시세가 늘어 군집 순서가 바뀌어도 캐릭터가 뒤섞이지 않게).
  - 없으면: 아래 FIRST_RUN 순서(군집 크기 순)대로. 109종목 2018~2026, step 5, seed 0 결과를 보고 붙인 이름이다.
  저장 후 centroids.png 를 눈으로 보고 이름이 모양과 맞는지 꼭 확인한다.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import chart_match as cm

if not hasattr(cm, "CENTROID_CSV"):
    sys.exit("이 스크립트는 옛 10형(대표 선 군집화)용입니다. 지금 9형 템플릿은 kospi200_pattern/select_n_patterns.py 로 학습하고\n"
             "output/learned_templates.json 을 similar_chart/data/pattern_templates.json 으로 복사합니다.")

ap = argparse.ArgumentParser()
ap.add_argument("--k", type=int, default=10)
ap.add_argument("--step", type=int, default=5, help="구간을 몇 거래일씩 밀면서 뽑을지")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--save", action="store_true", help="대표 선을 data/shape_centroids.csv 로 저장")
args = ap.parse_args()
OUT = HERE / "output"
OUT.mkdir(exist_ok=True)
W = cm.SETTINGS.match.window
# 첫 군집화(군집 크기 순 1~10)에 붙인 형
FIRST_RUN = ["slide_stop", "stair_up", "breakdown", "crash_base", "breakout",
             "rest_top", "spike_back", "u", "mountain", "v"]


# ─── 1. 선 모으기 ───────────────────────────────────────────────────
def collect():
    Z, meta = [], []
    for code, px in cm.load_prices().items():
        for end in range(W + cm.SETTINGS.match.smooth, len(px), args.step):
            closes = cm.window_closes(px, end)
            if closes is None or (closes <= 0).any():
                continue
            line = cm.make_line(closes)
            if line["z"].std() == 0:
                continue
            raw = line["raw"]
            Z.append(line["z"])
            meta.append((code, px.index[end], raw[-1] / raw[0] - 1, line["amp"]))
    return np.array(Z), pd.DataFrame(meta, columns=["code", "end", "ret", "amp"])


# ─── 2. k-평균 (numpy) ──────────────────────────────────────────────
def kmeans(X, k, rng, n_init=8, iters=100):
    best = None
    for _ in range(n_init):
        C = [X[rng.integers(len(X))]]                                   # k-means++ 초기값
        d2 = ((X - C[0]) ** 2).sum(1)
        for _ in range(k - 1):
            C.append(X[rng.choice(len(X), p=d2 / d2.sum())])
            d2 = np.minimum(d2, ((X - C[-1]) ** 2).sum(1))
        C = np.array(C)
        for _ in range(iters):
            D = (X ** 2).sum(1)[:, None] - 2 * X @ C.T + (C ** 2).sum(1)[None]
            lab = D.argmin(1)
            newC = np.array([X[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
            if np.allclose(newC, C):
                break
            C = newC
        inertia = D[np.arange(len(X)), lab].sum()
        if best is None or inertia < best[2]:
            best = (lab, C, inertia)
    return best


# ─── 3. 군집 이름 붙이기 (모양 묘사) ─────────────────────────────────
def describe(c):
    n = len(c)
    i_min, i_max = int(c.argmin()), int(c.argmax())
    first, last = c[0], c[-1]
    r = np.corrcoef(c, np.arange(n))[0, 1]
    parts = [f"직선상관 {r:+.2f}", f"최저 {i_min + 1}일째", f"최고 {i_max + 1}일째",
             f"시작 {first:+.1f} → 끝 {last:+.1f}"]
    return ", ".join(parts)


def name_clusters(C) -> list[str]:
    """군집 대표 선 → 형 키. 기존 대표 선이 있으면 상관이 큰 짝부터 1:1로 붙인다."""
    if not cm.CENTROID_CSV.exists():  # 처음 한 번만: FIRST_RUN 순서
        if len(C) != len(FIRST_RUN):
            raise SystemExit(f"k={len(C)}: 형 이름(FIRST_RUN {len(FIRST_RUN)}개)과 수가 달라 저장할 수 없음")
        return FIRST_RUN
    df = pd.read_csv(cm.CENTROID_CSV, index_col="key")
    old = {}
    for k in df.index:                         # 구간 길이가 바뀌었으면(예: 30→20일) 기존 대표 선을 새 길이로 늘이거나 줄여 비교
        v = df.loc[k].to_numpy(dtype=float)
        old[k] = np.interp(np.linspace(0, 1, W), np.linspace(0, 1, len(v)), v)
    if len(C) != len(old):
        raise SystemExit(f"k={len(C)}: 기존 형 {len(old)}개와 수가 달라 저장할 수 없음")
    pairs = sorted(((np.corrcoef(c, o)[0, 1], i, k) for i, c in enumerate(C) for k, o in old.items()), reverse=True)
    out, used = [None] * len(C), set()
    for r, i, k in pairs:
        if out[i] is None and k not in used:
            out[i], _ = k, used.add(k)
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(args.seed)
    X, meta = collect()
    print(f"선 {len(X):,}개 ({meta['code'].nunique()}종목, {args.step}거래일 간격)")

    # 엘보: k별 군집 내 거리 합
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(HERE.parent))
    from run_match import _font
    _font()
    sub = X[rng.choice(len(X), min(8000, len(X)), replace=False)]
    ks = list(range(3, 17))
    inert = [kmeans(sub, k, rng, n_init=3)[2] for k in ks]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.plot(ks, np.array(inert) / inert[0], "o-", color="#3182f6")
    ax.set_xlabel("군집 수 k"); ax.set_ylabel("군집 내 거리 합 (k=3 기준)"); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "elbow.png", dpi=120); plt.close(fig)

    lab, C, _ = kmeans(X, args.k, rng)
    meta["cluster"] = lab
    order = meta["cluster"].value_counts().index.tolist()            # 큰 군집부터
    remap = {old: new for new, old in enumerate(order)}
    meta["cluster"] = meta["cluster"].map(remap)
    C = C[order]

    summ = meta.groupby("cluster").agg(n=("ret", "size"), ret=("ret", "mean"), amp=("amp", "mean"))
    summ["share"] = summ["n"] / summ["n"].sum() * 100
    summ["shape_desc"] = [describe(c) for c in C]
    keys = name_clusters(C) if (args.save or cm.CENTROID_CSV.exists() or args.k == len(FIRST_RUN)) else [None] * args.k
    summ["key"] = keys
    summ["name"] = [cm.SHAPE_BY_KEY[k].name if k else "" for k in keys]
    summ["character"] = [cm.SHAPE_BY_KEY[k].character if k else "" for k in keys]
    summ.to_csv(OUT / "clusters.csv", encoding="utf-8-sig")

    # 그림: 군집별 대표 선 + 예시 20개
    nc = 5
    nr = int(np.ceil(args.k / nc))
    fig, axes = plt.subplots(nr, nc, figsize=(16, 3.3 * nr), squeeze=False)
    x = np.arange(1, W + 1)
    for j, ax in enumerate(axes.flat):
        if j >= args.k:
            ax.axis("off"); continue
        idx = np.where(meta["cluster"].to_numpy() == j)[0]
        for i in rng.choice(idx, min(20, len(idx)), replace=False):
            ax.plot(x, X[i], color="#3182f6", alpha=0.12, lw=1)
        ax.plot(x, C[j], color="#f04452", lw=3)
        s = summ.loc[j]
        label = f"{s['name']} → {s['character']}" if s["name"] else ""
        ax.set_title(f"군집 {j + 1} · {s['share']:.1f}% · {W}일 평균 {s['ret']:+.0%}\n{label}", fontsize=10)
        ax.set_xticks([]); ax.set_yticks([]); ax.set_ylim(-2.8, 2.8)
    fig.tight_layout(); fig.savefig(OUT / "centroids.png", dpi=110); plt.close(fig)

    pd.set_option("display.width", 200)
    print(summ[["share", "ret", "amp", "name", "character", "shape_desc"]].round(3).to_string())
    if args.save:
        cm.DATA_DIR.mkdir(exist_ok=True)
        df = pd.DataFrame(C, index=pd.Index(keys, name="key"), columns=[f"d{i + 1}" for i in range(W)])
        df.round(5).to_csv(cm.CENTROID_CSV, encoding="utf-8-sig")
        print(f"저장 → {cm.CENTROID_CSV}  (centroids.png 로 이름이 맞는지 확인하세요)")
