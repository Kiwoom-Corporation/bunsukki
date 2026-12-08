"""
경향 화면 '차트 분석' 카드 문구: 사례 차트(종목 봉 차트) 자체를 두세 줄로 풀어 쓴다.

  chart_facts(candle, name, side)   차트에서 숫자를 뽑는다 (화면 차트의 '매매일 전 12주 ~ 매매일' 구간. 화면에 함께 나오는 매매일 뒤 1주는 문장에 쓰지 않는다)
  rule_comment(facts)               규칙으로 만든 문장 (LLM이 없거나 실패할 때)
  llm_comment(facts)                로컬 LLM 문장 (OpenAI 호환 API: Ollama · LM Studio · llama.cpp server)
  fill_comments(habits, ...)        결과 JSON의 경향마다·종목마다 stock["comment"] 를 채운다
  carry_comments(new, old)          같은 사례(습관·종목·매매일)면 예전 LLM 문장을 그대로 옮긴다

LLM은 숫자를 새로 계산하지 못하게 '이미 포맷한 숫자'만 넘기고, 답에 나온 % 숫자가 넘긴 값에 없으면 버린다
(한 번 다시 묻고, 그래도 틀리면 규칙 문장). 전망·추천·습관 평가는 하지 않는다 — 차트 흐름만.

환경변수
  CHART_LLM_URL     예: http://localhost:11434/v1  (없으면 LLM을 부르지 않고 규칙 문장만)
  CHART_LLM_MODEL   기본 exaone3.5:7.8b  (한국어가 자연스러운 작은 모델. qwen2.5:7b, gemma3:12b 등도 됨)
  CHART_LLM_KEY     LM Studio 등에서 키가 필요하면
  CHART_LLM_BUDGET  한 번 분석에서 LLM에 쓸 최대 초 (기본 40, 넘으면 남은 종목은 규칙 문장)
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import date

import numpy as np

WEEKS = 12                     # frontend/src/components/CandleChart.tsx WEEKS_BEFORE 와 같게
WINDOW = f"{WEEKS}w"            # 문장이 어느 구간을 보고 쓴 것인지 (구간을 바꾸면 예전 문장은 옮기지 않는다)
DEFAULT_MODEL = "exaone3.5:7.8b"


def _pct(x: float, nd: int = 1) -> str:
    return f"{x * 100:+.{nd}f}%"


def _won(v: float) -> str:
    return f"{round(v):,}원"


def _minus_months(d: str, months: int) -> str:
    y, m, dd = map(int, d.split("-"))
    m -= months
    while m <= 0:
        m, y = m + 12, y - 1
    # JS Date.UTC 처럼 넘치는 날짜는 다음 달로 (예: 8-31 - 12주 → 3-03)
    import calendar
    last = calendar.monthrange(y, m)[1]
    if dd > last:
        m, dd = (m % 12) + 1, dd - last
        if m == 1:
            y += 1
    return f"{y:04d}-{m:02d}-{dd:02d}"


def _window(c: dict) -> tuple[int, int]:
    """화면 trimCase 의 앞부분과 같은 구간 [a, end] = 매매일 전 12주 ~ 매매일"""
    from datetime import timedelta
    end = min(c["trade"], len(c["c"]) - 1)
    cut = (date.fromisoformat(c["dates"][end]) - timedelta(weeks=WEEKS)).isoformat()
    a = next((k for k, d in enumerate(c["dates"]) if d >= cut), 0)
    return a, end


# ════════════════════════════════════════════════════════════════════
# 차트 → 숫자
# ════════════════════════════════════════════════════════════════════
def chart_facts(candle: dict, name: str, side: str) -> dict | None:
    if not candle or len(candle.get("c", [])) < 25:
        return None
    a, e = _window(candle)
    C = np.array(candle["c"], dtype=float)
    H, L, O = (np.array(candle[k], dtype=float) for k in ("h", "l", "o"))
    dates = candle["dates"]
    w = slice(a, e + 1)
    px = C[e]

    f: dict = {"name": name, "side": "매수" if side == "buy" else "매도", "date": dates[e],
               "start": dates[a], "close": px}
    f["chg_period"] = px / C[a] - 1                       # 화면 차트 위 등락률과 같은 값
    if e >= 20:
        f["chg_20d"] = px / C[e - 20] - 1
    if e >= 5:
        f["chg_5d"] = px / C[e - 5] - 1

    hi_i = a + int(np.argmax(H[w]))
    lo_i = a + int(np.argmin(L[w]))
    f["hi"], f["hi_date"], f["lo"], f["lo_date"] = H[hi_i], dates[hi_i], L[lo_i], dates[lo_i]
    f["from_hi"] = px / H[hi_i] - 1
    f["from_lo"] = px / L[lo_i] - 1
    rng = H[hi_i] - L[lo_i]
    f["pos"] = (px - L[lo_i]) / rng if rng > 0 else 0.5       # 0 = 구간 바닥, 1 = 구간 꼭대기

    def ma(n):
        return float(C[e - n + 1: e + 1].mean()) if e + 1 >= n else None
    m5, m20, m60 = ma(5), ma(20), ma(60)
    f["ma"] = {"5": m5, "20": m20, "60": m60}
    if m5 and m20 and m60:
        f["align"] = "정배열" if m5 > m20 > m60 else ("역배열" if m5 < m20 < m60 else "뒤섞임")
    if m20:
        f["vs_ma20"] = px / m20 - 1
    if m60:
        f["vs_ma60"] = px / m60 - 1

    # 달마다 흐름 (구간 안 월말 종가 기준)
    months, prev = [], C[a - 1] if a > 0 else C[a]
    cur = dates[a][:7]
    for k in range(a, e + 1):
        last = k == e or dates[k + 1][:7] != dates[k][:7]
        if last:
            months.append((int(cur[5:7]), C[k] / prev - 1, k == e))
            prev, cur = C[k], dates[k + 1][:7] if k < e else cur
    f["months"] = months

    # 가장 크게 빠진 / 오른 5거래일
    r5 = [(C[k] / C[k - 5] - 1, k) for k in range(max(a + 5, 5), e + 1)]
    if r5:
        dn, dk = min(r5)
        up, uk = max(r5)
        f["drop5"], f["drop5_date"] = dn, dates[dk]
        f["jump5"], f["jump5_date"] = up, dates[uk]

    # 변동성: 최근 20거래일 vs 구간 전체 (일간 등락 표준편차)
    rets = C[a + 1: e + 1] / C[a: e] - 1
    if len(rets) >= 40:
        f["vol_ratio"] = float(np.std(rets[-20:]) / np.std(rets)) if np.std(rets) > 0 else 1.0

    # 매매 전날까지 연속 상승/하락
    st, k = 0, e - 1
    if k >= 1:
        up = C[k] > C[k - 1]
        while k >= 1 and (C[k] > C[k - 1]) == up and C[k] != C[k - 1]:
            st, k = st + 1, k - 1
        f["streak"] = st if up else -st
    f["body"] = C[e] / O[e] - 1                           # 매매일 봉 몸통
    return f


def _dir(x: float) -> str:
    return "상승" if x > 0.03 else "하락" if x < -0.03 else "보합"


def facts_text(f: dict) -> str:
    """LLM에 넘기는 사실 목록. 작은 모델이 지어내지 않도록 필요한 것만, 숫자는 다 포맷하고 방향은 말로 붙인다."""
    sd = f["side"]
    ln = [f"종목: {f['name']}",
          f"12주 등락률: {_pct(f['chg_period'])} ({_dir(f['chg_period'])})"]
    if f.get("months"):
        full = [(m, r) for m, r, part in f["months"] if not part]
        if full:
            mu, ru = max(full, key=lambda x: x[1])
            md, rd = min(full, key=lambda x: x[1])
            if ru > 0.05:
                ln.append(f"가장 많이 오른 달: {mu}월 {_pct(ru)}")
            if rd < -0.05:
                ln.append(f"가장 많이 내린 달: {md}월 {_pct(rd)}")
    if "drop5" in f and f["drop5"] < -0.08:
        ln.append(f"가장 크게 빠진 5거래일: {_md(f['drop5_date'])}까지 {_pct(f['drop5'])}")
    if "chg_20d" in f:
        ln.append(f"{sd}하기 전 20거래일 등락률: {_pct(f['chg_20d'])} ({_dir(f['chg_20d'])})")
    ln.append(f"12주 최고가: {_won(f['hi'])} ({_md(f['hi_date'])})")
    ln.append(f"{sd}한 날 주가는 12주 최고가보다 {abs(f['from_hi']) * 100:.1f}% 낮음")
    ln.append(f"{sd}한 날 12주 가격대 안 위치: {_pos(f['pos'])}")
    if "align" in f:
        desc = {"정배열": "정배열 (짧은 선이 위, 오르는 흐름)", "역배열": "역배열 (짧은 선이 아래, 내리는 흐름)",
                "뒤섞임": "뒤섞임 (방향이 뚜렷하지 않음)"}[f["align"]]
        ln.append(f"{sd}한 날 이동평균선(5·20·60일): {desc}")
    if "vs_ma20" in f:
        ln.append(f"{sd}한 날 주가는 20일선 {'위' if f['vs_ma20'] >= 0 else '아래'}")
    return "\n".join(ln)


def _md(d: str) -> str:
    return f"{int(d[5:7])}월 {int(d[8:10])}일"


def _ida(word: str) -> str:
    """받침에 맞춘 '~였어요/이었어요'"""
    last = ord(word[-1]) - 0xAC00
    return word + ("이었어요" if 0 <= last < 11172 and last % 28 else "였어요")


def _pos(p: float) -> str:
    return ("꼭대기 근처" if p >= 0.85 else "위쪽" if p >= 0.6 else "가운데" if p >= 0.4
            else "아래쪽" if p >= 0.15 else "바닥 근처")


# ════════════════════════════════════════════════════════════════════
# 규칙 문장 (LLM 없을 때)
# ════════════════════════════════════════════════════════════════════
def rule_comment(f: dict) -> list[str]:
    side = f["side"]
    chg = f["chg_period"]
    # ① 큰 흐름
    if abs(chg) <= 0.03:
        first = f"{WEEKS}주 동안 {_pct(chg)}로 거의 제자리였어요"
    else:
        first = f"{WEEKS}주 동안 {abs(chg) * 100:.1f}% {'올랐어요' if chg > 0 else '내렸어요'}"
    if f.get("drop5", 0) < -0.08:
        first = first.replace("였어요", "였고").replace("올랐어요", "올랐고").replace("내렸어요", "내렸고")
        first += f", {_md(f['drop5_date'])}까지 5거래일 동안 {abs(f['drop5']) * 100:.1f}% 급락한 구간도 있었어요"
    out = [first + "."]
    # ② 매매일 자리
    where = _pos(f["pos"])
    if f["from_hi"] > -0.03:
        out.append(f"{side}한 날은 {WEEKS}주 최고가 바로 아래, 구간 {_ida(where)}.")
    else:
        out.append(f"{side}한 날 주가는 {WEEKS}주 최고가보다 {abs(f['from_hi']) * 100:.1f}% 낮은 구간 {_ida(where)}.")
    # ③ 이동평균선
    if "align" in f:
        ma20 = f.get("vs_ma20")
        tail = "" if ma20 is None else f" 주가는 20일선 {'위' if ma20 >= 0 else '아래'}에 있었어요."
        head = {"정배열": "이동평균선은 짧은 선이 위에 있는 정배열(상승 흐름)이었고",
                "역배열": "이동평균선은 짧은 선이 아래에 있는 역배열(하락 흐름)이었고",
                "뒤섞임": "이동평균선이 뒤섞여 방향이 뚜렷하지 않았고"}[f["align"]]
        out.append(head + ("," + tail if tail else "요.").replace(", 주가는", ", 주가는"))
        if not tail:
            out[-1] = out[-1].replace("이었고요.", "이었어요.").replace("않았고요.", "않았어요.")
    return out[:3]


# ════════════════════════════════════════════════════════════════════
# 로컬 LLM
# ════════════════════════════════════════════════════════════════════
SYSTEM = (
    "너는 주식 차트를 초보 투자자에게 쉽게 풀어 주는 설명가야. '차트 데이터'에 적힌 사실만으로 "
    "이 종목의 지난 12주 차트를 2~3문장으로 설명해.\n"
    "지킬 것:\n"
    "- 모든 문장은 '~했어요', '~였어요'처럼 해요체 과거형으로 끝낸다. '~했다', '~습니다'는 쓰지 않는다.\n"
    "- 한 문장은 50자 안팎으로 짧게. 종목 이름은 쓰지 않는다.\n"
    "- 데이터에 없는 내용(봉 색깔, 연속 상승·하락, 거래량, 뉴스, 이유)은 절대 쓰지 않는다.\n"
    "- 숫자는 데이터에 적힌 값을 그대로 쓰고 '약'을 붙이지 않는다.\n"
    "- 전망, 추천, 좋다·나쁘다 평가, '우려', '신호', '기대', '현재'는 쓰지 않는다.\n"
    "- 1문장: 12주 큰 흐름. 2문장: 매매한 날이 그 흐름에서 어떤 자리였는지. 3문장(선택): 이동평균선.\n"
    "- 문장마다 줄을 바꾸고 번호·기호 없이 문장만 쓴다."
)

# 형식을 보여 주는 예시 하나 (가상 종목·가상 숫자: 답에 이 숫자가 나오면 검사에서 걸러진다)
EXAMPLE_FACTS = """종목: 가나전자
12주 등락률: +34.2% (상승)
가장 많이 오른 달: 7월 +21.7%
가장 많이 내린 달: 4월 -8.3%
매수하기 전 20거래일 등락률: +6.4% (상승)
12주 최고가: 81,300원 (8월 27일)
매수한 날 주가는 12주 최고가보다 2.9% 낮음
매수한 날 12주 가격대 안 위치: 꼭대기 근처
매수한 날 이동평균선(5·20·60일): 정배열 (짧은 선이 위, 오르는 흐름)
매수한 날 주가는 20일선 위"""
EXAMPLE_ANSWER = """12주 동안 34.2% 올랐고, 특히 7월에 21.7% 뛰며 상승을 이끌었어요.
매수한 날은 최고가보다 2.9% 낮은, 12주 가격대의 꼭대기 근처였어요.
이동평균선은 짧은 선이 위에 놓인 정배열로 오르는 흐름이 이어지던 때였어요."""

BANNED = re.compile(r"(추천|사세요|파세요|전망|기대|우려|신호|긍정|부정|잠재|현재|앞으로|것으로 보|가능성|"
                    r"양봉|음봉|거래량|연속|뉴스|호재|악재|강력|성장세|놀라|대단|인상적|약 ?[+-]?\d)")


def _allowed_numbers(ft: str) -> set[str]:
    nums = set()
    for m in re.finditer(r"\d+(?:\.\d+)?%", ft):
        nums.add(m.group())
    return nums


def _pairs_and_won(ft: str) -> tuple[set[tuple[int, str]], set[str]]:
    """사실 목록에서 (달, %숫자) 짝과 원 금액을 모은다"""
    pairs = set()
    for line in ft.split("\n"):
        ms = [int(x) for x in re.findall(r"(\d+)월", line)]
        for m in ms:
            for v in re.findall(r"\d+(?:\.\d+)?%", line):
                pairs.add((m, v))
    won = set(re.findall(r"\d[\d,]*원", ft))
    return pairs, won


def _tidy(lines: list[str], f: dict) -> list[str]:
    """다시 물을 필요 없이 고칠 수 있는 것: 부호 중복, '약·정확히', 종목 이름"""
    name = re.escape(f["name"])
    out = []
    for s in lines:
        s = re.sub(r"[+-](\d+(?:\.\d+)?%)", r"\1", s)              # '하락' 이 있으니 부호는 뺀다
        s = re.sub(r"(약|정확히|대략)\s*(?=\d)", "", s)
        s = re.sub(name + r"(의)?\s*주가(는|가)", "주가는", s)
        s = re.sub(name + r"(은|는|이|가)\s", "주가는 ", s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        out.append(s)
    return out


def _check(lines: list[str], allowed: set[str], f: dict, ft: str = "") -> str | None:
    """문제가 없으면 None, 있으면 이유 (다시 물을 때 알려 준다)"""
    if not 2 <= len(lines) <= 3:
        return "한 줄에 한 문장씩, 모두 2~3문장으로 써 주세요"
    text = " ".join(lines)
    for s in lines:
        if not re.search(r"요[.!]?$", s):
            return "모든 문장을 '~어요'로 끝내 주세요"
        if len(s) > 70:
            return "문장을 더 짧게 써 주세요"
    for m in re.finditer(r"\d+(?:\.\d+)?%", text):
        if m.group() not in allowed:
            return f"데이터에 없는 숫자({m.group()})를 쓰지 마세요"
    pairs, won = _pairs_and_won(ft)
    for m in re.finditer(r"(\d+)월[^,.%\d]{0,10}(\d+(?:\.\d+)?%)", text):   # '3월에 34.7%' 짝이 맞는지
        if (int(m.group(1)), m.group(2)) not in pairs:
            return f"{m.group(1)}월과 {m.group(2)}는 데이터에서 짝이 아니에요. 데이터에 적힌 달과 숫자를 그대로 쓰세요"
    for w in re.findall(r"\d[\d,]*원", text):
        if w not in won:
            return f"데이터에 없는 금액({w})을 쓰지 마세요"
    if (b := BANNED.search(text)):
        return f"'{b.group()}' 같은 말은 쓰지 마세요"
    if f["name"] in text:
        return "종목 이름은 쓰지 마세요"
    al = f.get("align")
    if ("정배열" in text and al != "정배열") or ("역배열" in text and al != "역배열"):
        return "이동평균선 배열을 데이터대로 써 주세요"
    first, chg = lines[0], f["chg_period"]          # 첫 문장 방향이 12주 등락과 맞는지
    up = re.search(r"(올랐|오른|상승|뛰었)", first)
    dn = re.search(r"(내렸|내린|하락|빠졌|떨어)", first)
    if (chg > 0.03 and dn and not up) or (chg < -0.03 and up and not dn):
        return "12주 흐름의 방향을 데이터대로 써 주세요"
    return None


def _clean(text: str) -> list[str]:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    out = []
    for s in re.split(r"\n+", text.strip()):
        s = re.sub(r"^\s*(?:[-*•·]|\d+[.)])\s*", "", s).strip().strip('"“”').replace("**", "")
        if s:
            out.append(s)
    # 한 줄에 여러 문장을 붙여 쓴 경우도 문장 하나 = 한 줄로 나눈다 (그래서 문장 수 검사가 정확해진다)
    return [x.strip() for line in out for x in re.split(r"(?<=[요다죠]\.)\s+", line) if x.strip()]


def llm_config() -> dict | None:
    url = os.getenv("CHART_LLM_URL", "").rstrip("/")
    if not url:
        return None
    return {"url": url, "model": os.getenv("CHART_LLM_MODEL", DEFAULT_MODEL), "key": os.getenv("CHART_LLM_KEY", "")}


def _chat(cfg: dict, messages: list[dict], temperature: float, timeout: float) -> str:
    body = json.dumps({"model": cfg["model"], "temperature": temperature, "max_tokens": 220, "stream": False,
                       "messages": [{"role": "system", "content": SYSTEM}] + messages}).encode()
    req = urllib.request.Request(cfg["url"] + "/chat/completions", data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {cfg['key']}"} if cfg["key"] else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def llm_comment(f: dict, cfg: dict, timeout: float = 90, tries: int = 3, log=None) -> list[str] | None:
    ft = facts_text(f)
    allowed = _allowed_numbers(ft)
    msgs = [{"role": "user", "content": f"차트 데이터\n{EXAMPLE_FACTS}"},
            {"role": "assistant", "content": EXAMPLE_ANSWER},
            {"role": "user", "content": f"차트 데이터\n{ft}"}]
    for n in range(tries):
        try:
            raw = _chat(cfg, msgs, 0.3 if n == 0 else 0.1, timeout)
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
            return None
        lines = _tidy(_clean(raw), f)
        why = _check(lines, allowed, f, ft)
        if why is None:
            return lines
        if log:
            log(f"    ✗ {why}: {' / '.join(lines)[:120]}")
        # 틀린 이유를 알려 주고 다시 (대화에 이어 붙임)
        msgs = msgs[:3] + [{"role": "assistant", "content": raw},
                           {"role": "user", "content": f"{why}. 같은 데이터로 다시 써 주세요."}]
    return None


# ════════════════════════════════════════════════════════════════════
# 결과 JSON 채우기
# ════════════════════════════════════════════════════════════════════
def case_key(hid: str, stock: dict) -> str:
    c = stock.get("candle") or {}
    d = c["dates"][c["trade"]] if c.get("dates") else ""
    return f"{hid}:{stock['code']}:{d}"


def comment_for(hid: str, side: str, stock: dict, cfg: dict | None, deadline: float | None = None,
                log=None) -> dict | None:
    f = chart_facts(stock.get("candle"), stock["name"], side)
    if f is None:
        return None
    if cfg and (deadline is None or time.time() < deadline):
        lines = llm_comment(f, cfg, log=log)
        if lines:
            return {"lines": lines, "by": "llm", "model": cfg["model"], "key": case_key(hid, stock), "win": WINDOW,
                    "made": date.today().isoformat()}
    return {"lines": rule_comment(f), "by": "rule", "key": case_key(hid, stock), "win": WINDOW}


def _still_ok(lines: list[str], side: str, stock: dict) -> bool:
    f = chart_facts(stock.get("candle"), stock["name"], side)
    if f is None:
        return False
    ft = facts_text(f)
    return _check(_clean("\n".join(lines)), _allowed_numbers(ft), f, ft) is None


def fill_comments(habits: dict, cfg: dict | None = "env", budget: float | None = None,
                  force: bool = False, log=None) -> dict:
    """habits = 결과 JSON의 habits. 이미 LLM 문장이 있고 같은 사례면 건너뛴다 (force=True면 다시)."""
    if cfg == "env":
        cfg = llm_config()
    budget = budget if budget is not None else float(os.getenv("CHART_LLM_BUDGET", "40"))
    deadline = time.time() + budget if budget > 0 else None
    for t in habits.get("items", []):
        for s in t.get("stocks", []):
            old = s.get("comment")
            if (not force and old and old.get("by") == "llm" and old.get("win") == WINDOW
                    and old.get("key") == case_key(t["id"], s)):
                if _still_ok(old["lines"], t["side"], s):      # 검사가 바뀌어도 통과하는 문장만 그대로 둔다
                    continue
                if log:
                    log(f"  {t['title']} · {s['name']}: 예전 문장이 지금 검사를 통과하지 못해 다시 만들어요")
            if not force and old and not cfg and old.get("win") == WINDOW:
                continue
            t0 = time.time()
            s["comment"] = comment_for(t["id"], t["side"], s, cfg, deadline, log)
            if log and s["comment"]:
                log(f"  {t['title']} · {s['name']}: [{s['comment']['by']} {time.time() - t0:.1f}s] "
                    + " / ".join(s["comment"]["lines"]))
    return habits


def carry_comments(new_habits: dict, old_habits: dict | None) -> int:
    """다시 분석해도 같은 사례(습관·종목·매매일)면 예전 LLM 문장을 옮긴다. 옮긴 수를 돌려준다."""
    if not old_habits:
        return 0
    old = {c["key"]: c for t in old_habits.get("items", []) for s in t.get("stocks", [])
           if (c := s.get("comment")) and c.get("by") == "llm" and c.get("key") and c.get("win") == WINDOW}
    n = 0
    for t in new_habits.get("items", []):
        for s in t.get("stocks", []):
            c = old.get(case_key(t["id"], s))
            if c:
                s["comment"] = c
                n += 1
    return n
