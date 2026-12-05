import { useEffect, useRef, useState } from "react";
import CandleChart, { SPAN_FILL, hlineColor, lineColor } from "../components/CandleChart";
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
  useEffect(() => {
    setSi(0);
  }, [t.id]);
  const s = t.stocks[si];
  // 차트 위 등락률: 사례 차트면 그 구간, 아니면(예전 결과) 최근 1년
  const change = s?.candle ? s.candle.c[s.candle.c.length - 1] / s.candle.c[0] - 1 : s?.change ?? null;
  // 제목 밑엔 '우연이라면 …' 통계 문장, 차트 분석 첫 줄엔 조건 설명(desc)
  const hasRate = t.base != null && t.obs != null && t.insights.length > 0;
  const lead = hasRate ? t.insights[0].replace(/\.$/, "") : t.desc;
  const notes = hasRate ? [t.desc, ...t.insights.slice(1)] : t.insights;
  return (
    <div className="page">
      <div className="t-head">
        <h1>{t.title}</h1>
        <h2>{t.level === "습관" ? "습관이 있어요" : "경향이 보여요"}</h2>
        <p className="t-cond">{lead}</p>
      </div>

      {s && (
        <div className="card chart-card">
          <div className="chart-head">
            <b>{s.name}</b>
            <span className={upDown(change)}>{ratio(change)}</span>
            <small>{s.candle ? (s.count > 1 ? `${s.count}건 중 가장 최근 사례` : "가장 최근 사례") : "최근 1년"}</small>
          </div>
          {s.candle ? (
            <>
              <CandleChart data={s.candle} side={t.side} />
              <div className="axis-row">
                <span>{dot(s.candle.dates[0])}</span>
                <span>{dot(s.candle.dates[s.candle.dates.length - 1])}</span>
              </div>
              <CaseLegend c={s.candle} side={t.side} />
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

      <Judge t={t} notes={notes} />

      <Perf t={t} horizon={horizon} />

      <div className="card analysis">
        <h4>
          <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden>
            <path d="M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2z" fill="none" stroke="#191f28" strokeWidth="1.8" strokeLinejoin="round" />
          </svg>
          차트 분석
        </h4>
        {/* 차트 분석 문구는 따로 채울 자리 */}
      </div>
      <Note />
    </div>
  );
}

// 사례 차트 범례: 차트에 그린 것만, 그린 순서대로
function CaseLegend({ c, side }: { c: CaseChart; side: "buy" | "sell" }) {
  const marks = c.marks ?? [{ i: c.trade, side, label: side === "buy" ? "다음 날 매수" : "다음 날 매도" }];
  return (
    <div className="legend">
      {c.span && <span><i className="sw span" style={{ background: SPAN_FILL }} />{c.span.label}</span>}
      {c.trigger >= 0 && (
        <span><i className="sw trig" />{c.trigger_label || "조건이 생긴 날"} ({dot(c.dates[c.trigger]).slice(5)})</span>
      )}
      {(c.lines ?? []).map((x) => (
        <span key={x.label}><i className="sw line" style={{ background: lineColor(x.label) }} />{x.label}</span>
      ))}
      {(c.hlines ?? []).map((x) => (
        <span key={x.label}><i className="sw dash" style={{ borderColor: hlineColor(x.muted) }} />{x.label}</span>
      ))}
      {marks.map((m, k) => (
        <span key={k}><i className={`sw ${m.side}`} />{m.label} ({dot(c.dates[m.i]).slice(5)})</span>
      ))}
    </div>
  );
}

// 우연 대비 판정: 확신도·보정 배율 + 근거 문구 (3단계 바·점수 배지는 없음)
function Judge({ t, notes }: { t: T; notes: string[] }) {
  const sc = score(t);
  if (!sc && notes.length === 0) return null;
  const less = t.tail === "less";
  return (
    <div className="card judge">
      <h4>통계 판정</h4>
      {notes.length > 0 && <ul>{notes.map((x, i) => <li key={i}>{x}</li>)}</ul>}
      {sc && (
        <>
          <div className="judge-tiles">
            <div><small>확신도</small><b>{(sc.conf * 100).toFixed(1)}%</b></div>
            <div><small>강도(보정 배율)</small><b>{sc.lift.toFixed(2)}배</b></div>
          </div>
          <p className="judge-note">
            확신도 = 이 {t.level === "습관" ? "습관" : "경향"}이 우연보다 {less ? "드물게" : "자주"} 나타났을 확률이에요.
            {t.level !== "습관" && " 아직 매매가 적어 확실하진 않아요."}
          </p>
        </>
      )}
    </div>
  );
}

// 확신도: 실제 비율 ~ Beta(k+1, n-k+1) 일 때 우연 비율(base)보다 클(less면 작을) 확률
// 보정 배율: 우연 비율 쪽으로 PRIOR건만큼 당긴 비율 ÷ 우연 비율 (건수가 적을수록 1배 쪽으로 줄어듦)
const PRIOR = 10;
function score(t: T): { conf: number; lift: number } | null {
  const { n, k, base } = t;
  if (base == null || !(base > 0 && base < 1) || !(n > 0)) return null;
  const a = k + 1, b = n - k + 1, N = 4000;
  const xs = Array.from({ length: N - 1 }, (_, j) => (j + 1) / N);
  const ld = xs.map((x) => (a - 1) * Math.log(x) + (b - 1) * Math.log(1 - x));
  const m = Math.max(...ld);
  let tot = 0, above = 0;
  xs.forEach((x, j) => {
    const w = Math.exp(ld[j] - m);
    tot += w;
    if (x > base) above += w;
  });
  const pGreater = tot > 0 ? above / tot : 0.5;
  const shrunk = (k + PRIOR * base) / (n + PRIOR);
  return { conf: t.tail === "less" ? 1 - pGreater : pGreater, lift: shrunk / base };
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
