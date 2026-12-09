import { useEffect, useMemo, useRef, useState } from "react";
import CandleChart, { HILITE, SPAN_OPACITY, TRIG_OPACITY, lineColor, trimCase, type Region } from "../components/CandleChart";
import LineChart from "../components/LineChart";
import { BackIcon, Note } from "../components/bits";
import { dot, ratio, short, upDown, won } from "../format";
import type { AnalysisResult, CaseChart, Tendency as T } from "../types";

// Figma 'Re-design · Bad Move 컬러' · 경향 (기능 1 습관 분석 결과). 가로로 넘기는 1~3페이지.
//   위쪽: ‹ 1 / 3 › 와 진행 막대. 첫 페이지의 ‹ 는 계좌 선택으로 돌아간다.
export default function Tendency({ data, onBack, onNext }: { data: AnalysisResult; onBack: () => void; onNext: () => void }) {
  const items = data.habits.items;
  const [page, setPage] = useState(0);
  // 성과 카드에서 고른 기간(거래일). 처음에는 내가 실제로 들고 있던 기간에 가장 가까운 것. 경향을 넘겨도 유지한다
  const [hz, setHz] = useState(data.habits.my_horizon ?? data.habits.horizon);
  const strip = useRef<HTMLDivElement>(null);

  const go = (i: number) => {
    const el = strip.current;
    if (el) el.scrollTo({ left: i * el.clientWidth, behavior: "smooth" });
  };
  const onScroll = () => {
    const el = strip.current;
    if (el) setPage(Math.round(el.scrollLeft / el.clientWidth));
  };

  return (
    <section className="screen tendency">
      <header className="t-top">
        <div className="t-nav">
          <button onClick={page > 0 ? () => go(page - 1) : onBack} aria-label={page > 0 ? "이전 경향" : "뒤로"}>
            <BackIcon />
          </button>
          <b>{items.length ? `${page + 1} / ${items.length}` : ""}</b>
          <button className="next" onClick={page < items.length - 1 ? () => go(page + 1) : onNext}
                  aria-label={page < items.length - 1 ? "다음 경향" : "내 영웅 확인하기"}>
            <BackIcon />
          </button>
        </div>
        {items.length > 1 && (
          <div className="segs" aria-hidden>
            {items.map((_, i) => <i key={i} className={i <= page ? "on" : ""} />)}
          </div>
        )}
      </header>
      <div className="page-strip" ref={strip} onScroll={onScroll}>
        {items.length === 0 ? (
          <div className="page">
            <div className="t-head">
              <h1><span className="hl">아직 뚜렷한</span><br />경향이 없어요</h1>
              <p className="t-cond">매매가 더 쌓이면 습관이 보이기 시작해요</p>
            </div>
          </div>
        ) : (
          items.map((t) => <Page key={t.id} t={t} horizon={data.habits.horizon} horizons={data.habits.horizons} hz={hz} onHz={setHz}
            mine={data.habits.my_horizon} holdDays={data.habits.hold_days} median={data.habits.perf_stat === "median"} />)
        )}
      </div>
      {/* 아래 버튼은 마지막 경향(경향이 없을 때 포함)에서만: 앞 경향에서는 밀거나 위쪽 ‹ › 로 넘긴다 */}
      {page >= items.length - 1 && (
        <div className="sticky-cta">
          <button className="btn" onClick={onNext}>내 영웅 확인하기</button>
        </div>
      )}
    </section>
  );
}

// 종목 버튼 줄. 한 줄로 밀어서 보는데, 뒤에 종목이 더 있는지 알 수 있도록
//   ① 더 있는 쪽 끝에 화살표(누르면 그쪽으로 넘어감)  ② 아래에 지금 위치를 보여 주는 막대를 둔다.
//   종목이 한 줄에 다 들어오면 둘 다 나오지 않는다.
function Chips({ stocks, si, onPick }: { stocks: T["stocks"]; si: number; onPick: (i: number) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [st, setSt] = useState({ left: false, right: false, pos: 0, size: 1 });   // 왼쪽·오른쪽에 더 있는지, 막대의 위치·길이(0~1)
  const measure = () => {
    const el = ref.current;
    if (!el) return;
    const max = el.scrollWidth - el.clientWidth;
    setSt({
      left: el.scrollLeft > 2, right: el.scrollLeft < max - 2,
      pos: max > 0 ? el.scrollLeft / el.scrollWidth : 0, size: max > 0 ? el.clientWidth / el.scrollWidth : 1,
    });
  };
  useEffect(() => {
    measure();
    const el = ref.current;
    const ro = el && typeof ResizeObserver !== "undefined" ? new ResizeObserver(measure) : null;
    if (el && ro) ro.observe(el);
    return () => ro?.disconnect();
  }, [stocks]);
  // 고른 종목이 가운데쯤 오게 (이 줄 안에서만 움직인다 — 경향을 넘기는 바깥 스크롤은 건드리지 않는다)
  useEffect(() => {
    const el = ref.current;
    const b = el?.children[si] as HTMLElement | undefined;
    if (el && b) el.scrollTo({ left: Math.max(0, b.offsetLeft - (el.clientWidth - b.offsetWidth) / 2), behavior: "smooth" });
  }, [si, stocks]);
  const by = (dir: number) => {
    const el = ref.current;
    if (el) el.scrollBy({ left: dir * el.clientWidth * 0.7, behavior: "smooth" });
  };
  const arrow = (
    <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden>
      <path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
  return (
    <div className="chips-wrap">
      <div className="chips" ref={ref} onScroll={measure}>
        {stocks.map((x, i) => (
          <button key={x.code} className={i === si ? "on" : ""} onClick={() => onPick(i)}>
            {x.name}
          </button>
        ))}
      </div>
      {st.left && <button className="chips-arrow l" aria-label="앞쪽 종목 보기" onClick={() => by(-1)}>{arrow}</button>}
      {st.right && <button className="chips-arrow r" aria-label="뒤쪽 종목 더 보기" onClick={() => by(1)}>{arrow}</button>}
      {st.size < 1 && (
        <div className="chips-bar" aria-hidden>
          <i style={{ left: `${st.pos * 100}%`, width: `${st.size * 100}%` }} />
        </div>
      )}
    </div>
  );
}

type HzProps = {
  horizon: number; horizons?: number[]; hz: number; onHz: (h: number) => void;
  mine?: number | null; holdDays?: number | null; median?: boolean;   // 내 보유 기간에 가장 가까운 기간 · 그 보유 기간 · 수익률이 중앙값인지
};

function Page({ t, ...hzProps }: { t: T } & HzProps) {
  const [si, setSi] = useState(0);
  const [info, setInfo] = useState<Region | null>(null);   // 차트를 누른 영역 → 그 영역의 설명 카드
  useEffect(() => {
    setSi(0);
  }, [t.id]);
  useEffect(() => {
    setInfo(null);
  }, [t.id, si]);
  const s = t.stocks[si];
  // 사례 차트는 매매일 전 12주 ~ 매매일 뒤 1주만 (13주)
  const cc = useMemo(() => (s?.candle ? trimCase(s.candle) : null), [s]);
  // 차트 위 등락률: 사례 차트면 차트 시작(12주 전) ~ 매매일, 아니면(예전 결과) 최근 1년
  const change = cc ? cc.c[cc.trade] / cc.c[0] - 1 : s?.change ?? null;
  // 누른 영역에 보여 줄 게 있을 때만 카드를 연다 (같은 영역을 다시 누르면 닫힘)
  const tap = (r: Region) => setInfo((v) => (v === r || (r === "chart" && !cc?.lines?.length) ? null : r));
  const tapHint = cc && (cc.span || cc.trigger >= 0 ? "분홍 영역을 누르면 설명, " : cc.lines?.length ? "차트를 누르면 설명, " : "");
  return (
    <div className="page">
      <div className="t-head">
        <h1><span className="hl">{t.title}</span></h1>
        <h2>{t.level === "습관" ? "습관이 있어요" : "경향이 보여요"}</h2>
        <p className="t-cond">{t.desc}</p>
      </div>

      {s && (
        <div className="card chart-card">
          <div className="chart-head">
            <b>{s.name}</b>
            <span className={upDown(change)}>{ratio(change)}</span>
            <small>{s.candle ? (s.count > 1 ? `${s.count}건 중 가장 최근 사례` : "가장 최근 사례") : "최근 1년"}</small>
          </div>
          {cc ? (
            <>
              <CandleChart data={cc} side={t.side} active={info} onTap={tap}
                           overlay={info && <CaseInfo c={cc} kind={info} onClose={() => setInfo(null)} />} />
              <p className="cc-hint">{tapHint}봉을 꾹 누르면 날짜·가격이 나와요 · 옆으로 밀면 이전 흐름</p>
            </>
          ) : (
            <>
              <LineChart values={s.closes} height={150} stroke="#3182f6" fill="rgba(49,130,246,.16)" endDot={false}
                         marks={s.marks.map((d) => s.dates.indexOf(d)).filter((i) => i >= 0)} yLabels={short} />
              <div className="axis-row">
                <span>{dot(s.dates[0])}</span>
                <span>{dot(s.dates[s.dates.length - 1])}</span>
              </div>
              <div className="legend">
                <span><i className="sw dot" />이 패턴으로 {t.side === "buy" ? "매수" : "매도"}한 날 ({s.count}건)</span>
              </div>
            </>
          )}
          {(t.stock_total ?? 0) > t.stocks.length && (
            <p className="chips-note">이 패턴으로 {t.side === "buy" ? "매수" : "매도"}한 {t.stock_total}종목 중 건수가 많은 {t.stocks.length}종목</p>
          )}
          {t.stocks.length > 1 && <Chips stocks={t.stocks} si={si} onPick={setSi} />}
        </div>
      )}

      <Perf t={t} {...hzProps} />

      <div className="card analysis">
        <h4>{s?.comment?.by === "llm" ? "AI 차트 분석" : "차트 분석"}</h4>
        {s?.comment?.lines?.length ? (
          <>
            {s.comment.lines.map((x, i) => <p key={i}>{x}</p>)}
            <small>{s.name} 차트만 보고 {s.comment.by === "llm" ? "AI가 쓴" : "정리한"} 설명이에요 · 투자 권유가 아니에요</small>
          </>
        ) : (
          <p className="empty">이 사례는 차트 설명이 아직 없어요</p>
        )}
      </div>
      <Note />
    </div>
  );
}

// 사례 차트 설명 카드: 누른 영역에 대한 것만.
//   기준선(예: 60거래일 최고가)·매수 날짜는 차트에 이미 글씨로 보이니 카드에는 넣지 않는다.
function CaseInfo({ c, kind, onClose }: { c: CaseChart; kind: Region; onClose: () => void }) {
  const lines = c.lines ?? [];
  let body = null;
  if (kind === "span" && c.span) {
    body = (
      <>
        <b><i className="sw" style={{ background: HILITE, opacity: SPAN_OPACITY * 3 }} />{c.span.label}</b>
        <small>{dot(c.dates[c.span.from])} ~ {dot(c.dates[c.span.to])}</small>
      </>
    );
  } else if (kind === "trigger" && c.trigger >= 0) {
    body = (
      <>
        <b><i className="sw" style={{ background: HILITE, opacity: TRIG_OPACITY + 0.3 }} />{c.trigger_label || "조건이 생긴 날"}</b>
        <small>{dot(c.dates[c.trigger])}</small>
      </>
    );
  } else if (kind === "chart" && lines.length) {
    body = lines.map((x) => (
      <span key={x.label}><i className="sw line" style={{ background: lineColor(x.label) }} />{x.label}</span>
    ));
  }
  if (!body) return null;
  return (
    <div className="cc-info" role="dialog" aria-label="차트 설명" onClick={onClose}>
      {body}
    </div>
  );
}

// 가운데가 0: 플러스는 오른쪽 빨강, 마이너스는 왼쪽 파랑 (Figma 경향 화면)
function Bar({ v, max }: { v: number | null | undefined; max: number }) {
  return (
    <div className="track-row">
      <Track v={v} max={max} />
      <span className={upDown(v)}>{ratio(v)}</span>
    </div>
  );
}

function Track({ v, max }: { v: number | null | undefined; max: number }) {
  // 가운데 세로선이 0%. 막대는 그 선에 붙어서 플러스면 오른쪽(빨강), 마이너스면 왼쪽(파랑)으로 뻗는다
  const w = v == null ? 0 : Math.min(50, (Math.abs(v) / max) * 50);
  const up = v != null && v >= 0;
  return (
    <div className="track">
      {/* key: 부호가 바뀌면 새로 그려서 가운데에서부터 다시 뻗게 한다 */}
      <div key={up ? "up" : "down"} className={"fill " + (up ? "up" : "down")} style={{ width: `${w}%` }} />
      <i className="zero" />
    </div>
  );
}

function Perf({ t, horizon, horizons, hz, onHz, mine, holdDays, median }: { t: T } & HzProps) {
  // 기간별 성과가 있으면 고른 기간(5·20·60·120거래일)의 것을 쓴다. 예전 분석 결과에는 없어서 기본 기간만 보여 준다
  const picked = t.perfs?.[String(hz)];
  const p = picked ?? t.perf;
  const days = picked ? hz : horizon;
  const tabs = (horizons ?? []).filter((h) => t.perfs?.[String(h)]);
  if (p.kind === "hold") {
    const d = p.ret_habit ?? 0;
    return (
      <div className="card perf">
        <small>조건에 걸린 날 팔았을 때와 비교</small>
        <h3>버틴 쪽이 <b className={upDown(d)}>{ratio(d)}</b> {d >= 0 ? "더 나았어요" : "손해였어요"}</h3>
        <div className="perf-row">
          <span>버틴 결과</span><em>{p.n_habit}건 · 평균 {Math.round(p.days ?? 0)}거래일</em>
        </div>
        <Bar v={d} max={Math.max(0.02, Math.abs(d))} />
      </div>
    );
  }
  const a = p.ret_habit ?? null;
  const b = p.ret_all ?? null;
  const diff = (a ?? 0) - (b ?? 0);
  const max = Math.max(0.02, Math.abs(a ?? 0), Math.abs(b ?? 0));
  const verb = t.side === "buy" ? "매수" : "매도";
  const label = <small>{verb} {days}거래일 후 {t.side === "buy" ? "수익률" : "주가 변화"}{median ? " (중앙값)" : ""}</small>;
  // 내가 실제로 들고 있던 기간에 가장 가까운 버튼에 점을 찍는다 (매수 패턴에서만: 판 뒤의 주가 변화는 보유 기간과 상관없다)
  const my = t.side === "buy" && mine != null && holdDays != null && tabs.includes(mine) ? mine : null;
  const held = Math.round(holdDays ?? 0);
  const seg = tabs.length > 1 && (
    <>
      <div className="seg hz" role="tablist" aria-label="수익률을 보는 기간">
        {tabs.map((h) => (
          <button key={h} role="tab" aria-selected={h === days} className={(h === days ? "on" : "") + (h === my ? " mine" : "")} onClick={() => onHz(h)}>{h}일</button>
        ))}
      </div>
      {my != null && <p className="perf-mine"><i />내 보유 기간(보통 {held < 1 ? "하루 이내" : `${held}거래일`})에 가장 가까운 기간</p>}
    </>
  );
  if (!p.n_habit) {
    // 기간이 길면 최근 매매는 아직 그만큼 지나지 않았다
    return (
      <div className="card perf">
        {label}
        {seg}
        <h3 className="perf-none">이 패턴으로 {verb}한 뒤 {days}거래일이 지난 매매가 아직 없어요</h3>
      </div>
    );
  }
  return (
    <div className="card perf">
      {label}
      {seg}
      <h3>
        이 패턴 {t.side === "buy" ? "수익률이 전체 수익률" : "이후 주가가 전체 매도"}보다 <b className={upDown(diff)}>{diff > 0 ? "+" : ""}{(diff * 100).toFixed(1)}%p</b>{" "}
        {diff >= 0 ? "높아요" : "낮아요"}
      </h3>
      <div className="perf-row">
        <span>이 패턴</span><em>{p.n_habit}건 / {won(p.amt_habit ?? 0)}</em>
      </div>
      <Bar v={a} max={max} />
      <div className="perf-row">
        <span>전체</span><em>{p.n_all}건 / {won(p.amt_all ?? 0)}</em>
      </div>
      <Bar v={b} max={max} />
    </div>
  );
}
