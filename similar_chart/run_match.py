"""
유사 차트 찾기 실행.

    python similar_chart/run_match.py --csv data/real_trades_fixed.csv --user 홍길동
    python similar_chart/run_match.py --sample 30 --user 가상투자자      # 실제 시세 위 무작위 매수로 시험

입력 CSV: 마이데이터 형식 (code, name, datetime, side(매수/매도), qty, price, amount) — 기능 1과 같음.
거래원장 엑셀은 기능 1의 05번을 먼저 돌리면 생기는 data/real_trades_fixed.csv 를 쓰면 된다.

결과 → similar_chart/output/<사용자>/
  result.json   화면용 데이터 (대표 캐릭터, 맞는 종목, 매매별 닮은 종목, 선 좌표)
  report.md     읽기용 요약
  type_picks.png  내 대표형 선 vs '이 유형과 맞는 종목' 선
  matches.png   매매별: 내 매수 직전 선 vs 제일 닮은 코스피200 종목 선
  ../web/<사용자>.html  Figma '영웅본색' 화면 (영웅 확인 → 이 유형과 맞는 종목 → 영웅 순위)
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chart_match import (BUNSUKKI, OUT_DIR, SETTINGS, SHAPE_BY_KEY, SHAPES, analyze_user, load_candidate_codes,
                         load_names, load_prices)


# ─── 입력 ───────────────────────────────────────────────────────────
def sample_trades(prices: dict, n: int, seed: int = 7) -> pd.DataFrame:
    """실제 시세 위에 무작위로 n번 사고 10거래일 뒤 판다 (성향 없는 가상 투자자)."""
    rng = np.random.default_rng(seed)
    codes = [c for c, px in prices.items() if len(px) > 300]
    rows = []
    for _ in range(n):
        c = codes[rng.integers(len(codes))]
        px = prices[c]
        i = int(rng.integers(40, len(px) - 15))
        for side, j in (("매수", i), ("매도", i + 10)):
            p = float(px["close"].iloc[j])
            rows.append({"code": c, "datetime": px.index[j] + pd.Timedelta(hours=10), "side": side,
                         "qty": 10, "price": p, "amount": 10 * p})
    return pd.DataFrame(rows).sort_values("datetime").reset_index(drop=True)


# ─── 출력 ───────────────────────────────────────────────────────────
def _r(x, nd=1):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def _shape_info(key):
    s = SHAPE_BY_KEY[key]
    return {"key": s.key, "name": s.name, "character": s.character}


def to_json(res: dict, names: dict, user: str, source: str) -> dict:
    nm = lambda c: names.get(c, c)
    tab = res["type_table"]
    s = SHAPE_BY_KEY[res["type"]]
    return {
        "user": user,
        "asof": f"{res['asof']:%Y-%m-%d}",
        "candidate_source": source,
        "n_candidates": res["n_candidates"],
        "window_days": SETTINGS.match.window,
        "type": {"key": s.key, "name": s.name, "character": s.character, "title": s.title, "quote": s.quote,
                 "desc": s.desc, "n": int(tab.loc[s.key, "n"]), "share": _r(tab.loc[s.key, "share"] * 100)},
        "type_table": [{**_shape_info(k), "n": int(r.n), "share": _r(r.share * 100)} for k, r in tab.iterrows()],
        "picks_same_type": res["picks_same_type"],
        "picks": [{"rank": i + 1, "code": p["code"], "name": nm(p["code"]), "score": _r(p["score"]),
                   "shape": _shape_info(p["shape"]["key"]),
                   "matched_buy": {"code": p["from_buy"][0], "name": nm(p["from_buy"][0]),
                                   "date": f"{p['from_buy'][1]:%Y-%m-%d}"},
                   "line": [_r(v, 3) for v in res["candidates"][p["code"]]["line"]["z"]]}
                  for i, p in enumerate(res["picks"])],
        "portfolio": [{"rank": i + 1, "code": p["code"], "name": nm(p["code"]), "score": _r(p["score"]),
                       "same_type": p["same_type"], "close": _r(p["closes"][-1], 0),
                       "closes": [_r(v, 0) for v in p["closes"]], "dates": [f"{d:%m.%d}" for d in p["dates"]],
                       "line": [_r(v, 3) for v in res["candidates"][p["code"]]["line"]["z"]]}
                      for i, p in enumerate(res["portfolio"])],
        "ranking": [{"rank": None if r["ret"] is None else i + 1, **_shape_info(r["key"]),
                     "ret": None if r["ret"] is None else _r(r["ret"] * 100, 2),
                     "start": f"{r['start']:%Y-%m-%d}", "end": f"{r['end']:%Y-%m-%d}",
                     "dates": [f"{d:%m.%d}" for d in r["dates"]], "series": [_r(v * 100, 2) for v in r["series"]],
                     "holdings": [{"code": h["code"], "name": nm(h["code"]), "score": _r(h["score"]),
                                   "ret": _r(h["ret"] * 100, 2)} for h in r["holdings"]]}
                    for i, r in enumerate(res["ranking"])],
        "trades": [{"code": b["code"], "name": nm(b["code"]), "buy_date": f"{b['date']:%Y-%m-%d}",
                    "shape": _shape_info(b["shape"]["key"]), "fit": _r(b["shape"]["fit"]), "rule": b["shape"]["rule"],
                    "line": [_r(v, 3) for v in b["line"]["z"]],
                    "match": None if b["match"] is None else {
                        "code": b["match"]["code"], "name": nm(b["match"]["code"]),
                        "score": _r(b["match"]["sim"]["score"]), "shape_pct": _r(b["match"]["sim"]["shape"]),
                        "corr": _r(b["match"]["sim"]["corr"], 3), "amp_pct": _r(b["match"]["sim"]["amp_pct"]),
                        "shape": _shape_info(b["match"]["shape"]["key"]),
                        "line": [_r(v, 3) for v in res["candidates"][b["match"]["code"]]["line"]["z"]]}}
                   for b in res["buys"]],
        "skipped": res["skipped"],
    }


def write_report(j: dict, path: Path) -> None:
    t = j["type"]
    L = [f"# {j['user']}님의 차트 성향: {t['character']} ({t['name']})", "",
         f"- 기준일(전날): {j['asof']} / 비교 구간: {j['window_days']}거래일 / 후보: {j['n_candidates']}종목 ({j['candidate_source']})",
         f"- 매수 {sum(r['n'] for r in j['type_table'])}건 중 {t['n']}건({t['share']}%)이 {t['name']}", "",
         "## 형별 분포", "", "| 형 | 캐릭터 | 매수 수 | 비율 |", "|---|---|---|---|"]
    L += [f"| {r['name']} | {r['character']} | {r['n']} | {r['share']}% |" for r in j["type_table"]]
    L += ["", f"## 이 유형과 맞는 종목 = {t['character']} 포트폴리오 (지금 {t['name']} 대표 선과 가장 닮은 순)", "",
          "| 순위 | 종목 | 대표 선 일치 |", "|---|---|---|"]
    L += [f"| {p['rank']} | {p['name']} ({p['code']}) | {p['score']} |" for p in j["portfolio"]]
    rk = j["ranking"]
    L += ["", f"## 캐릭터별 지난 20거래일 수익률 순위 ({rk[0]['start']} → {rk[0]['end']})", "",
          "20거래일 전 선으로 짠 캐릭터 포트폴리오(3종목 같은 비중)를 지금까지 들고 있었을 때.", "",
          "| 순위 | 캐릭터 | 형 | 수익률 | 종목 |", "|---|---|---|---|---|"]
    L += [f"| {r['rank']} | {r['character']} | {r['name']} | {r['ret']:+.2f}% | "
          + ", ".join(f"{h['name']} {h['ret']:+.1f}%" for h in r["holdings"]) + " |" if r["ret"] is not None else
          f"| - | {r['character']} | {r['name']} | 순위 없음 | 그날 이 모양이던 종목 없음 |" for r in rk]
    L += ["", f"## 내 매수와 닮은 종목 (지금 {t['name']} 선을 그리는 코스피200)" +
          ("" if j["picks_same_type"] else " ※ 지금 같은 형인 종목이 없어 형 상관없이 유사도 순"), "",
          "| 순위 | 종목 | 유사도 | 지금 형 | 가장 닮은 내 매수 |", "|---|---|---|---|---|"]
    L += [f"| {p['rank']} | {p['name']} ({p['code']}) | {p['score']} | {p['shape']['name']} | "
          f"{p['matched_buy']['name']} {p['matched_buy']['date']} |" for p in j["picks"]]
    L += ["", "## 매매별 제일 닮은 종목 (1등 1종목)", "",
          "| 매수 | 종목 | 매수 직전 형 | 닮은 종목 | 유사도 | 모양 | 상관 | 출렁임 | 그 종목 지금 형 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in j["trades"]:
        m = r["match"] or {}
        L.append(f"| {r['buy_date']} | {r['name']} | {r['shape']['name']}({r['shape']['character']}) | "
                 f"{m.get('name', '-')} | {m.get('score', '-')} | {m.get('shape_pct', '-')} | {m.get('corr', '-')} | "
                 f"{m.get('amp_pct', '-')} | {m.get('shape', {}).get('name', '-')} |")
    if j["skipped"]:
        L += ["", "## 제외한 매수", ""] + [f"- {s}" for s in j["skipped"]]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def _font():
    import matplotlib
    from matplotlib import font_manager
    have = {f.name for f in font_manager.fontManager.ttflist}
    for f in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR", "Noto Serif CJK KR",
              "Noto Sans CJK JP", "Noto Serif CJK JP"]:
        if f in have:
            matplotlib.rcParams["font.family"] = f
            break
    matplotlib.rcParams["axes.unicode_minus"] = False


def draw(j: dict, out: Path, max_trades: int = 24) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    _font()
    x = np.arange(1, j["window_days"] + 1)
    MINE, OTHER = "#3182f6", "#f04452"

    # 대표형: 내 그 형 매수 선(옅게) + 맞는 종목 상위 3
    t = j["type"]
    fig, axes = plt.subplots(1, 4, figsize=(16, 3.6), sharey=True)
    ax = axes[0]
    for r in j["trades"]:
        if r["shape"]["key"] == t["key"]:
            ax.plot(x, r["line"], color=MINE, alpha=0.35, lw=1.5)
    ax.set_title(f"내 {t['name']} 매수 선 ({t['n']}건)\n→ {t['character']}", fontsize=11)
    for ax, p in zip(axes[1:], j["picks"][:3]):
        mb = next(r for r in j["trades"] if r["code"] == p["matched_buy"]["code"] and r["buy_date"] == p["matched_buy"]["date"])
        ax.plot(x, mb["line"], color=MINE, lw=2, label=f"내 매수 {mb['name']} {mb['buy_date']}")
        ax.plot(x, p["line"], color=OTHER, lw=2, label=f"지금 {p['name']}")
        ax.set_title(f"{p['rank']}. {p['name']}  유사도 {p['score']}", fontsize=11)
        ax.legend(fontsize=8, loc="best", frameon=False)
    for ax in axes:
        ax.set_xticks([1, j["window_days"] // 2, j["window_days"]]); ax.grid(alpha=0.2); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "type_picks.png", dpi=130)
    plt.close(fig)

    # 매매별
    rows = [r for r in j["trades"] if r["match"]][:max_trades]
    if not rows:
        return
    nc = 4
    nr = int(np.ceil(len(rows) / nc))
    fig, axes = plt.subplots(nr, nc, figsize=(16, 3.2 * nr), squeeze=False)
    for ax, r in zip(axes.flat, rows):
        m = r["match"]
        ax.plot(x, r["line"], color=MINE, lw=2, label=f"내 매수 {r['name']}")
        ax.plot(x, m["line"], color=OTHER, lw=2, label=f"지금 {m['name']}")
        ax.set_title(f"{r['buy_date']} {r['shape']['name']}({r['shape']['character']})\n유사도 {m['score']}",
                     fontsize=10)
        ax.legend(fontsize=7, frameon=False)
        ax.set_xticks([]); ax.set_yticks([]); ax.spines[["top", "right"]].set_visible(False)
    for ax in list(axes.flat)[len(rows):]:
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(out / "matches.png", dpi=110)
    plt.close(fig)


def _spark(line, color, w=120, h=40) -> str:
    v = np.array(line, dtype=float)
    lo, hi = v.min(), v.max()
    ys = (h - 4) - (v - lo) / (hi - lo if hi > lo else 1) * (h - 8)
    xs = np.linspace(2, w - 2, len(v))
    pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(xs, ys))
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}"><polyline points="{pts}" fill="none" '
            f'stroke="{color}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/></svg>')


def preview_html(j: dict, path: Path) -> None:
    e = html.escape
    t = j["type"]
    my_lines = [r["line"] for r in j["trades"] if r["shape"]["key"] == t["key"]]
    avg = np.mean(np.array(my_lines), axis=0) if my_lines else np.zeros(j["window_days"])
    picks = "".join(
        f'<div class="row"><span class="rk">{p["rank"]}</span><div class="nm"><b>{e(p["name"])}</b>'
        f'<small>내 {e(p["matched_buy"]["name"])} {p["matched_buy"]["date"]} 매수와 닮음</small></div>'
        f'{_spark(p["line"], "#f04452", 90, 32)}<span class="sc">{p["score"]:.0f}%</span></div>'
        for p in j["picks"][:3])
    dist = "".join(f'<div class="bar"><span>{e(r["character"])} · {e(r["name"])}</span>'
                   f'<i style="width:{r["share"]}%"></i><em>{r["share"]}%</em></div>' for r in j["type_table"])
    trades = "".join(
        f'<div class="tr"><div><b>{e(r["name"])}</b> <small>{r["buy_date"]} · {e(r["shape"]["name"])}</small></div>'
        f'<div class="pair">{_spark(r["line"], "#3182f6", 70, 28)}<span>→</span>'
        f'{_spark(r["match"]["line"], "#f04452", 70, 28)}</div>'
        f'<div class="m">{e(r["match"]["name"])} <b>{r["match"]["score"]:.0f}%</b></div></div>'
        for r in j["trades"] if r["match"])
    doc = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(j['user'])} 차트 성향</title>
<style>
body{{margin:0;background:#f2f4f6;font-family:-apple-system,'Pretendard','Malgun Gothic',sans-serif;color:#191f28}}
.wrap{{max-width:390px;margin:0 auto;background:#fff;min-height:100vh;padding:20px 16px 40px;box-sizing:border-box}}
.sub{{text-align:center;color:#8b95a1;font-size:12px}} h1{{text-align:center;font-size:18px;margin:4px 0 14px}}
.card{{background:#fdeceb;border-radius:18px;padding:22px 16px;text-align:center}}
.card p{{margin:0;font-weight:700}} .card h2{{font-size:34px;margin:4px 0 10px}}
.line{{background:#fff;border-radius:12px;padding:10px;display:inline-block}}
.q{{color:#6b7684;font-size:13px;margin-top:10px}}
h3{{font-size:15px;margin:22px 0 8px}} ul{{margin:0;padding-left:18px;color:#4e5968;font-size:13px}}
.box{{border:1px solid #e5e8eb;border-radius:14px;padding:12px;margin-top:12px}}
.row{{display:flex;align-items:center;gap:10px;padding:8px 0}} .rk{{width:16px;font-weight:700}}
.nm{{flex:1;display:flex;flex-direction:column}} .nm small,.tr small{{color:#8b95a1;font-size:11px}}
.sc{{font-weight:700;color:#f04452;width:40px;text-align:right}}
.bar{{display:grid;grid-template-columns:110px 1fr 40px;align-items:center;gap:6px;font-size:12px;margin:4px 0}}
.bar i{{display:block;height:8px;background:#3182f6;border-radius:4px}} .bar em{{font-style:normal;color:#8b95a1}}
.tr{{display:grid;grid-template-columns:1fr auto;gap:2px 8px;padding:8px 0;border-top:1px solid #f2f4f6;font-size:13px}}
.pair{{display:flex;align-items:center;gap:4px;grid-row:span 2}} .m{{color:#4e5968;font-size:12px}}
.note{{color:#8b95a1;font-size:11px;margin-top:16px}}
</style></head><body><div class="wrap">
<div class="sub">유사 차트 · 기준일 {j['asof']}</div><h1>{e(j['user'])}님의 매매 성향은</h1>
<div class="card"><p>{e(t['title'])}</p><h2>{e(t['character'])}</h2>
<div class="line">{_spark(avg, '#3182f6', 220, 70)}</div>
<div class="q">“ {e(t['quote'])} ”</div></div>
<h3>{e(t['character'])} 본능은 {e(t['name'])}</h3>
<ul><li>{e(t['desc'])}</li><li>매수 {sum(r['n'] for r in j['type_table'])}건 중 {t['n']}건({t['share']}%)</li></ul>
<div class="box"><b>이 유형과 맞는 종목</b>{picks or '<p class="note">지금 맞는 종목이 없어요</p>'}</div>
<div class="box"><b>내 매수 형 분포</b>{dist}</div>
<div class="box"><b>매매별 제일 닮은 종목</b>{trades}</div>
<p class="note">파란 선 = 내 매수 직전 {j['window_days']}거래일, 빨간 선 = 그 종목의 최근 {j['window_days']}거래일.
후보 {j['n_candidates']}종목 ({e(j['candidate_source'])}). 투자 권유가 아닌 재미용 비교입니다.</p>
</div></body></html>"""
    path.write_text(doc, encoding="utf-8")


def build_web(j: dict) -> Path:
    """Figma '영웅본색' 화면(web/template.html)에 결과를 넣어 web/<사용자>.html 로 저장.
    캐릭터 그림(web/img/)을 상대 경로로 쓰므로 web 폴더 안에 만든다."""
    web = Path(__file__).resolve().parent / "web"
    tpl = (web / "template.html").read_text(encoding="utf-8")
    data = json.dumps({k: v for k, v in j.items() if k != "trades"}, ensure_ascii=False).replace("</", "<\\/")
    page = web / f"{j['user']}.html"
    page.write_text(tpl.replace("/*__DATA__*/null", data), encoding="utf-8")
    return page


# ─── 실행 ───────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="마이데이터 형식 체결 CSV")
    ap.add_argument("--sample", type=int, help="실제 시세 위 무작위 매수 N건으로 시험")
    ap.add_argument("--user", default="사용자")
    ap.add_argument("--account", default="키움증권 · 위탁종합", help="화면 맨 위 계좌 표시")
    ap.add_argument("--asof", help="기준일(전날) YYYY-MM-DD. 기본: 시세 캐시의 가장 최근 거래일")
    args = ap.parse_args()

    prices = load_prices()
    names = load_names()
    cand_codes, source = load_candidate_codes()
    if args.csv:
        trades = pd.read_csv(args.csv, dtype={"code": str})
        names.update({str(c).zfill(6): n for c, n in zip(trades["code"], trades.get("name", trades["code"]))})
    elif args.sample:
        trades = sample_trades(prices, args.sample)
    else:
        default = BUNSUKKI / "data" / "real_trades_fixed.csv"
        if not default.exists():
            sys.exit("--csv 또는 --sample 을 지정하세요 (data/real_trades_fixed.csv 도 없음)")
        trades = pd.read_csv(default, dtype={"code": str})

    print(f"후보: {source}")
    res = analyze_user(trades, prices, cand_codes, pd.Timestamp(args.asof) if args.asof else None)
    j = to_json(res, names, args.user, source)
    j["account"] = args.account
    out = OUT_DIR / args.user
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(j, out / "report.md")
    draw(j, out)
    page = build_web(j)

    t = j["type"]
    print(f"기준일 {j['asof']} · 후보 {j['n_candidates']}종목 · 매수 {len(j['trades'])}건 (제외 {len(j['skipped'])}건)")
    print(f"→ {t['character']} ({t['name']}, {t['share']}%)")
    for r in j["type_table"]:
        print(f"   {r['character']:<4} {r['name']:<10} {r['n']:>3}건 {r['share']:>5}%")
    print(f"이 유형과 맞는 종목({t['character']} 포트폴리오):", ", ".join(f"{p['name']}({p['score']})" for p in j["portfolio"][:3]))
    print("지난 20거래일 캐릭터 수익률 순위:", " > ".join(f"{r['character']} {r['ret']:+.2f}%" if r["ret"] is not None else f"{r['character']} 순위 없음" for r in j["ranking"]))
    print(f"결과 → {out}")
    print(f"화면 → {page}  (브라우저로 열기)")


if __name__ == "__main__":
    main()
