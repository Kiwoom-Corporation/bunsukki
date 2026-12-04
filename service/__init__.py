"""
영웅본색 서비스 계층 — 기능 1(습관 분석)과 기능 2(유사 차트·영웅)를 묶어 화면용 결과 JSON을 만든다.

  store.py     시세·종목·스냅샷·분석 결과 저장소 (LocalStore: PC 파일 / SupabaseStore: 배포)
  pipeline.py  analyze_ledger(): 거래원장 → 결과 JSON,  build_snapshot(): 매일 코스피200 계산
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # bunsukki/
for p in (ROOT, ROOT / "similar_chart"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
