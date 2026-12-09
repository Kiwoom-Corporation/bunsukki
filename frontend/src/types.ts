// service/pipeline.py 가 만드는 결과 JSON (바꾸면 둘 다 바꾼다)

export interface ShapeRef {
  key: string;
  name: string; // 형 이름 (예: 하락 후 멈춤형)
  character: string; // 캐릭터 (예: 동탁)
}

export interface TendencyStock {
  code: string;
  name: string;
  count: number;
  dates: string[]; // YYYY-MM-DD, 최근 1년
  closes: number[];
  change: number | null; // 기간 등락률 (0.1 = 10%)
  marks: string[]; // 이 패턴으로 매매한 날
  // 가장 최근 사례 봉 차트 (앞 30 ~ 뒤 10거래일, 신고가는 직전 60거래일까지) + 조건의 근거
  candle?: CaseChart;
  // '차트 분석' 카드: 이 사례 차트 자체를 두세 줄로 (by = llm: 로컬 LLM / rule: 규칙 문장)
  comment?: { lines: string[]; by: "llm" | "rule"; model?: string; key?: string } | null;
}

// service/pipeline.py case_chart. 인덱스는 모두 차트 안 위치. (예전 결과에는 marks 이후 항목이 없을 수 있다)
export interface CaseChart {
  dates: string[];
  o: number[];
  h: number[];
  l: number[];
  c: number[];
  trigger: number; // 조건이 생긴 날 (노란 띠), 없으면 -1
  trigger_label?: string;
  trade: number; // 이 사례의 매매일
  marks?: { i: number; side: "buy" | "sell"; label: string }[];
  span?: { from: number; to: number; label: string } | null; // 조건을 본 구간 (옅은 띠)
  lines?: { label: string; values: (number | null)[] }[]; // 이동평균선
  hlines?: { label: string; value: number; from: number; muted?: boolean }[]; // 가로 기준선 (from ~ 오른쪽 끝, muted = 회색 보조선)
}

export interface TendencyPerf {
  kind: "buy" | "sell" | "hold";
  ret_habit: number | null;
  n_habit: number;
  amt_habit?: number;
  ret_all?: number | null;
  n_all?: number;
  amt_all?: number;
  wins?: number;
  avg_habit?: number | null;   // 평균 (ret_* 가 중앙값인 결과에만 있다)
  avg_all?: number | null;
  days?: number | null;
}

export interface Tendency {
  id: string;
  name: string;
  title: string;
  level: "습관" | "경향";
  side: "buy" | "sell";
  tail: "greater" | "less";
  desc: string;
  verdict: string;
  n: number;
  k: number;
  base: number | null;
  obs: number | null;
  lift: number | null;
  p: number | null;
  perf: TendencyPerf;                      // 기본 기간(habits.horizon)의 성과
  perfs?: Record<string, TendencyPerf>;    // 기간별 성과. 키는 거래일 수("5" | "20" | "60" | "120" | "200"). 예전 분석 결과에는 없다
  stocks: TendencyStock[];        // 이 패턴에 걸린 건수가 많은 순, 최대 10종목
  stock_total?: number;           // 이 패턴에 걸린 종목 수 전체 (예전 결과에는 없음)
  insights: string[];
}

export interface PortfolioStock {
  rank: number;
  code: string;
  name: string;
  score: number;
  same_type: boolean;
  close: number;
  dates: string[]; // MM.DD
  closes: number[];
}

export interface RankingRow extends ShapeRef {
  rank: number | null; // 20거래일 전에 그 형이던 종목이 없으면 null (순위 없음, 목록 맨 아래)
  ret: number | null; // % (예: 11.01). 순위 없음이면 null, 이때 holdings · series 는 빈 배열
  start: string;
  end: string;
  dates: string[];
  series: number[]; // 누적 수익률 %
  holdings: { code: string; name: string; ret: number }[]; // 20거래일 전에 그 형이던 종목 전부 (유사도순)
}

export interface HeroType extends ShapeRef {
  title: string;
  quote: string;
  desc: string;
  n: number;
  share: number;
  total: number;
  unclassified?: number; // 어느 형과도 충분히 닮지 않은 매수 수 (total 에 포함)
  rank: number | null;
  ret: number | null;
}

export interface AnalysisResult {
  version: number;
  asof: string;
  account: { broker: string; label: string; masked: string };
  period: [string, string];
  habits: {
    weak: boolean;
    horizon: number;
    horizons?: number[];                   // 성과 카드에서 고를 수 있는 기간 (거래일)
    perf_stat?: "median";                  // 있으면 perf 의 ret_* 는 중앙값. 없으면(예전 결과) 평균
    hold_days?: number | null;             // 실제로 들고 있던 기간의 중앙값 (거래일, 사서 판 매매만)
    my_horizon?: number | null;            // hold_days 에 가장 가까운 선택 기간 → 성과 카드가 처음 보여 주는 기간
    items: Tendency[];
    summary: { trades: number; buys: number; sells: number; stocks: number };
  };
  hero: {
    type: HeroType;
    type_table: (ShapeRef & { n: number; share: number })[];
    portfolio: PortfolioStock[];
    matches: {
      code: string;
      name: string;
      date: string;
      shape: ShapeRef;
      line?: (number | null)[]; // 매수 직전 20거래일 선 (정규화한 모양, 가격 아님)
      match: { code: string; name: string; score: number } | null;
    }[];
  };
  ranking: RankingRow[];
}

export interface SampleAccount {
  id: string;
  broker: string;
  label: string;
  masked: string;
  asof: string;
  character: string;
  type: string;
  rank: number | null;
  ret: number | null;
}

export interface Account {
  id: string;
  result: AnalysisResult;
}

export interface CharacterInfo extends ShapeRef {
  title: string;
  quote: string;
  desc: string;
}

export interface CharactersResponse {
  asof: string;
  characters: CharacterInfo[];
  portfolios: Record<string, PortfolioStock[]>;
  ranking: RankingRow[];
}

// 종목 상세 시트 (GET /api/stocks/{code}): 최근 1년 일별 종가
export interface StockDetail {
  code: string;
  name: string;
  close: number;
  prev: number;
  change: number; // 전일 대비 (원)
  pct: number; // 전일 대비 (%)
  dates: string[]; // YYYY-MM-DD
  closes: number[];
}

// 종목 구성 변경 내역 (GET /api/characters/{key}/changes): 바뀐 날만, 최신순
export interface PortfolioChange {
  date: string; // YYYY-MM-DD
  added: { code: string; name: string }[];
  removed: { code: string; name: string }[];
}
export interface ChangesResponse {
  key: string;
  asof: string | null; // 가장 최근 스냅샷 날짜
  changes: PortfolioChange[];
}

// '이 유형과 맞는 종목' 화면에 필요한 것 (내 영웅이든 다른 캐릭터든)
export interface HeroView extends ShapeRef {
  title?: string; // 영웅 카드 문구 (영웅 상세의 카드)
  quote?: string;
  desc?: string; // 카드 뒷면 설명
  portfolio: PortfolioStock[];
  ranking: RankingRow[];
}
