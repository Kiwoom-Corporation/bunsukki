import { useEffect, useMemo, useRef, useState } from "react";
import CandleChart, { HILITE, SPAN_OPACITY, TRIG_OPACITY, lineColor, trimCase, type Region } from "../components/CandleChart";
import LineChart from "../components/LineChart";
import { Note, TopBar } from "../components/bits";
import { dot, ratio, short, upDown, won } from "../format";
import type { AnalysisResult, CaseChart, Tendency as T } from "../types";

// Figma 최종 · 경향 (기능 1 습관 분석 결과). 가로로 넘기는 1~3페이지.
export default function Tendency({ data, onBack, onNext }: { data: AnalysisResult; onBack: () => void; onNext: () => void }) {
  const items = data.habits.items;
  const [page, setPage] = useState(0);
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
      <TopBar
        onBack={onBack}
        right={
          items.length > 1 && (
            <span className="pager">
              {items.map((_, i) => (
                <button key={i} className={i === page ? "on" : ""} onClick={() => go(i)}>
                  {i + 1}
                </button>
              ))}
            </span>
          )
        }
      />
      {items.length > 1 && <p className="swipe-hint">← 밀어서 다음 경향 보기</p>}
      <div className="page-strip" ref={strip} onScroll={onScroll}>
        {items.length === 0 ? (
          <div className="page">
            <div className="t-head">
              <h1>아직 뚜렷한<br />경향이 없어요</h1>
              <p className="t-cond">매매가 더 쌓이면 습관이 보이기 시작해요</p>
            </div>
          </div>
        ) : (
          items.map((t) => <Page key={t.id} t={t} horizon={data.habits.horizon} />)
        )}
      </div>
      <div className="sticky-cta">
        <button className="btn" onClick={page < items.length - 1 ? () => go(page + 1) : onNext}>
          {page < items.length - 1 ? "다음 경향 보기" : "내 영웅 확인하기"}
        </button>
      </div>
    </section>
  );
}

function Page({ t, horizon }: { t: T; horizon: number }) {
  const [si, setSi] = useState(0);
  const [info, setInfo] = useState<Region | null>(null);   // 차트를 누른 영역 → 그 영역의 설명 카드
  useEffect(() => {
    setSi(0);
  }, [t.id]);
  useEffect(() => {
    setInfo(null);
  }, [t.id, si]);
  const s = t.stocks[si];
  // 사례 차트는 매매일 전 6개월 ~ 매매일만
  const cc = useMemo(() => (s?.candle ? trimCase(s.candle) : null), [s]);
  // 차트 위 등락률: 사례 차트면 그 구간, 아니면(예전 결과) 최근 1년
  const change = cc ? cc.c[cc.c.length - 1] / cc.c[0] - 1 : s?.change ?? null;
  // 누른 영역에 보여 줄 게 있을 때만 카드를 연다 (같은 영역을 다시 누르면 닫힘)
  const tap = (r: Region) => setInfo((v) => (v === r || (r === "chart" && !cc?.lines?.length) ? null : r));
  const tapHint = cc && (cc.span || cc.trigger >= 0 ? "노란 영역을 누르면 설명, " : cc.lines?.length ? "차트를 누르면 설명, " : "");
  return (
    <div className="page">
      <div className="t-head">
        <h1>{t.title}</h1>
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
          {t.stocks.length > 1 && (
            <div className="chips">
              {t.stocks.map((x, i) => (
                <button key={x.code} className={i === si ? "on" : ""} onClick={() => setSi(i)}>
                  {x.name}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <Perf t={t} horizon={horizon} />

      <div className="card analysis">
        <h4>
          <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden>
            <path d="M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2z" fill="none" stroke="#191f28" strokeWidth="1.8" strokeLinejoin="round" />
          </svg>
          차트 분석
        </h4>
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
  const w = v == null ? 0 : Math.min(50, (Math.abs(v) / max) * 50);
  const color = v != null && v >= 0 ? "var(--up)" : "var(--down)";
  return (
    <div className="track">
      <div className="fill" style={{ left: `${v != null && v >= 0 ? 50 : 50 - w}%`, width: `${w}%`, background: color }} />
    </div>
  );
}

function Perf({ t, horizon }: { t: T; horizon: number }) {
  const p = t.perf;
  if (p.kind === "hold") {
    const d = p.ret_habit ?? 0;
    return (
      <div className="card perf">
        <small>조건에 걸린 날 팔았을 때와 비교</small>
        <h3>버틴 쪽이 <b className={upDown(d)}>{ratio(d)}</b> {d >= 0 ? "더 나았어요" : "손해였어요"}</h3>
        <div className="perf-row">
          <span>버틴 결과 <em>{p.n_habit}건 · 평균 {Math.round(p.days ?? 0)}거래일</em></span>
          <span className={upDown(d)}>{ratio(d)}</span>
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
  return (
    <div className="card perf">
      <small>{verb} {horizon}거래일 후 {t.side === "buy" ? "수익률" : "주가 변화"}</small>
      <h3>
        전체 {t.side === "buy" ? "수익률" : "매도"}보다 <b className={upDown(diff)}>{diff > 0 ? "+" : ""}{(diff * 100).toFixed(1)}%p</b>{" "}
        {diff >= 0 ? "높아요" : "낮아요"}
      </h3>
      <div className="perf-row">
        <span>이 패턴 {t.side === "buy" ? "수익률" : "이후"} <em>{p.n_habit}건 / {won(p.amt_habit ?? 0)}</em></span>
        <span className={upDown(a)}>{ratio(a)}</span>
      </div>
      <Bar v={a} max={max} />
      <div className="perf-row">
        <span>전체 {t.side === "buy" ? "수익률" : "이후"} <em>{p.n_all}건 / {won(p.amt_all ?? 0)}</em></span>
        <span className={upDown(b)}>{ratio(b)}</span>
      </div>
      <Bar v={b} max={max} />
    </div>
  );
}
