import { Note, TopBar } from "../components/bits";
import { SHAPE_LINES, shapeLabel, shapePath } from "../shapes";
import { FlipCard, HeroSections } from "./Hero";
import { hero } from "../heroes";
import type { CharacterInfo, PortfolioStock, RankingRow } from "../types";

// 전체 영웅 순위에서 다른 캐릭터를 눌렀을 때: 그 캐릭터 카드 (영웅 확인 화면과 같은 모양, 계좌 정보 없음)
//   '본능' 설명은 카드 뒷면에만 (영웅 확인 화면과 같이)
export default function Character({ info, portfolio, ranking, onBack, onMore }: {
  info: CharacterInfo;
  portfolio: PortfolioStock[];
  ranking: RankingRow[];
  onBack: () => void;
  onMore: () => void;
}) {
  return (
    <section className="screen hero-screen detail character">
      <TopBar title="영웅" onBack={onBack} />
      <FlipCard t={info} back={(ink) => <ShapeEvidence info={info} ink={ink} />} />
      <div style={{ height: 28 }} />
      <HeroSections character={info.character} row={ranking.find((x) => x.key === info.key)} total={ranking.length}
                    portfolio={portfolio} onMore={onMore} />
      <Note />
    </section>
  );
}

// 다른 영웅 카드 뒷면: 내 매수 기록이 없으니, 이 영웅이 나오는 매수 직전 20거래일 '대표 모양'으로 설명
export function ShapeEvidence({ info, ink }: { info: CharacterInfo; ink: string }) {
  const h = hero(info.character);
  const v = SHAPE_LINES[info.key];
  const W = 280, H = 150, px = 12, py = 16;
  const endX = W - px, endY = v ? py + (1 - v[v.length - 1]) * (H - 2 * py) : 0;
  return (
    <>
      <p className="ev-why" style={{ color: ink }}>{info.character}형은 어떤 매매일까?</p>
      <p className="ev-title">매수 직전 20거래일 흐름</p>
      <p className="ev-sub">'{info.name}' 대표 모양 · 이런 차트에서 샀어요</p>
      {v && (
        <>
          <svg viewBox={`0 0 ${W + 34} ${H}`} width="100%" className="ev-chart" aria-hidden>
            <path d={shapePath(v, W, H, px, py)} fill="none" stroke={ink} strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx={endX} cy={endY} r="4.5" fill="#f04452" />
            <text x={endX + 7} y={endY + 4} fontSize="11" fill="#f04452" fontWeight="700">매수</text>
          </svg>
          <div className="ev-axis"><span>20거래일 전</span><span>{shapeLabel(info.name)}</span></div>
        </>
      )}
      <div className="ev-instinct">
        <b>{info.character} 본능은 · {h.instinct || info.name}</b>
        <ul>
          {info.desc && <li>{info.desc}</li>}
          <li>매수 직전 20거래일이 '{info.name}' 모양인 매매가 많으면 이 영웅이 나와요</li>
        </ul>
      </div>
    </>
  );
}
