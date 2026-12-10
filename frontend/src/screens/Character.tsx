import { Note, TopBar } from "../components/bits";
import { PatternBack } from "../components/CardBack";
import { FlipCard, HeroSections } from "./Hero";
import type { CharacterInfo, PortfolioStock, RankingRow } from "../types";

// 전체 영웅 순위에서 다른 캐릭터를 눌렀을 때: 그 캐릭터 카드 (영웅 확인 화면과 같은 모양, 계좌 정보 없음)
//   카드 뒷면: 이 형의 대표 곡선과 세부 차트 패턴 (Figma 뒷면 9종)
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
      <FlipCard t={info} back={<PatternBack shapeKey={info.key} character={info.character} name={info.name} desc={info.desc} />} />
      <div style={{ height: 28 }} />
      <HeroSections character={info.character} row={ranking.find((x) => x.key === info.key)} total={ranking.length}
                    portfolio={portfolio} onMore={onMore} />
      <Note />
    </section>
  );
}
