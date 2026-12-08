# 영웅본색 서비스 — 구조와 배포

차트 패턴으로 알아보는 나의 매매 성향. 기능 1(습관 분석) + 기능 2(유사 차트 · 영웅)를 하나의 앱으로 묶었다.

```
bunsukki/
├─ frontend/            React + TypeScript (Vite) — Figma '최종' 화면
├─ api/index.py         FastAPI (Vercel Python 함수)
├─ service/             분석 파이프라인 · 저장소 (API와 배치가 같이 씀)
├─ batch/               매일 배치(daily.py) · 처음 한 번 업로드(seed.py)
├─ supabase/schema.sql  표 · Storage 버킷
├─ batch/daily-workflow.yml      평일 18:00 KST 배치 → .github/workflows/daily.yml 로 옮겨서 사용
├─ habit_analysis.py    기능 1 분석기 (그대로)
└─ similar_chart/       기능 2 분석기 (그대로)
```

## 화면 흐름 (Figma 최종)

랜딩 → 금융사 연결 → (한 번에 연결: 계좌 선택 바텀시트 / 직접 연결·마이데이터 연동: 거래원장 엑셀 업로드)
→ 분석 중 → 분석 완료 → **경향**(기능 1, 1~3페이지) → **영웅 확인** → 이 유형과 맞는 종목 / 순위·홈

- 시연 계좌 3개(나무증권·신한 마이데이터·하나증권)를 '한 번에 연결'에서 바꿔 가며 볼 수 있다.
- 연결한 계좌는 브라우저에 기억되어, 다시 들어오면 순위/홈에서 계좌마다 '내 영웅' 카드가 보인다 (+ 버튼으로 계좌 추가).

## 데이터 흐름

```
GitHub Actions (평일 18:00)                  Vercel
 pykrx로 시세 받기 ─▶ Supabase Storage        /api/analyze  (업로드 원장 → 분석, 2~15초)
 코스피200 스냅샷 ─▶ snapshots 표   ◀──────── /api/analyses/{id}, /api/samples
 시연 계좌 3개 분석 ─▶ analyses 표                    ▲
                                              React 앱 (frontend/dist)
```

- 시세 받기(KRX 로그인 필요, 몇 분 걸림)는 Vercel 함수 시간 제한 때문에 GitHub Actions에서 한다.
- API는 Supabase에서 시세·스냅샷을 읽어 계산만 한다. 원장 파일은 저장하지 않고 결과만 저장한다.
- 시연 원장 3개는 개인 거래 기록이라 **git에 올리지 않는다** → Supabase Storage `ledgers/` (비공개).

## 배포 순서 (처음 한 번)

### 1. Supabase
1. supabase.com 에서 프로젝트 만들기 (Region: Northeast Asia (Seoul))
2. SQL Editor 에 `supabase/schema.sql` 붙여 넣고 실행 (표 3개 + 비공개 버킷 `prices`, `ledgers`)
3. 키 복사
   - **Secret key**: Project Settings → API Keys → Secret keys 의 `sb_secret_...` (눈 아이콘 → 복사). 서버에만, 절대 프론트에 넣지 않기
   - **Project URL**: Project Settings → General 의 Project ID → `https://<Project ID>.supabase.co`
   - (예전 service_role 키도 `SUPABASE_SERVICE_ROLE_KEY` 로 넣으면 동작하지만, 2027년 초 폐지 예정)

### 2. PC 데이터 올리기 (PowerShell, `bunsukki` 폴더)
```powershell
pip install -r requirements-dev.txt
$env:SUPABASE_URL = "https://xxxx.supabase.co"
$env:SUPABASE_SECRET_KEY = "sb_secret_..."
python -m batch.seed
```
시세 CSV 약 380개, 종목 마스터, 시연 원장 3개를 올리고 스냅샷·시연 계좌 분석까지 만든다.

### 3. GitHub Actions
`batch/daily-workflow.yml` 을 `.github/workflows/daily.yml` 로 옮겨 커밋한다 (PowerShell: `mkdir .github\workflows; move batch\daily-workflow.yml .github\workflows\daily.yml`).

비밀값 (Settings → Secrets and variables → Actions)
`SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `KRX_ID`, `KRX_PW`
→ Actions 탭에서 `daily-snapshot` 을 한 번 수동 실행(Run workflow)해 확인.

### 4. Vercel
1. vercel.com → Add New Project → 이 GitHub 저장소 선택, Root Directory 는 저장소 루트(`bunsukki`) 그대로
2. Environment Variables: `SUPABASE_URL`, `SUPABASE_SECRET_KEY`
3. Deploy. 설정은 `vercel.json` 에 있다 (프론트 빌드 → `frontend/dist`, `/api/*` → `api/index.py`, 서울 리전, 함수 60초)
4. 배포 주소에서 `/api/health` 가 `{"ok": true, "asof": "..."}` 면 정상

## PC에서 개발

```powershell
# 백엔드 (SUPABASE_URL 이 없으면 PC 파일 data/prices 로 동작)
pip install -r requirements-dev.txt
python -m service.cli snapshot     # 코스피200 스냅샷 → service/.local/
python -m service.cli samples      # 시연 원장 3개 분석 ('2차 프로젝트' 폴더의 거래내역_*.xlsx)
uvicorn api.index:app --reload --port 8000

# 프론트 (다른 창)
cd frontend
npm install
npm run dev                        # http://localhost:5173  (/api 는 8000으로 프록시)
```

- 사용자 이름: 기본 '성훈'. 주소 뒤에 `?name=홍길동` 또는 환경변수 `VITE_USER_NAME`
- 연결 화면 3D 일러스트: Figma '마이데이터 연결'의 그림을 PNG로 내보내 `frontend/public/img/connect.png` 로 넣으면 그 그림을 쓴다 (없으면 대체 그림)
- 여포 그림은 화면 캡처에서 잘라 낸 것이라 해상도가 낮다 → Figma에서 내보내 `frontend/public/img/yeopo.png` 덮어쓰기

## 알아 둘 제약

- **업로드 원장의 종목 범위:** 시세가 Supabase에 있는 종목만 분석된다 (코스피200 + 시연 원장 종목 + PC에서 올린 종목).
  그 밖의 종목은 결과의 `notes.no_price` 에 남고 빠진다. 늘리려면 PC에서 기능 1의 `05_run_real_ledger.py` 로 시세를 받은 뒤 `batch.seed` 다시 실행.
- **종목명 → 코드:** 종목 마스터(stocks 표)에 없는 이름은 빠진다 (예: 신한 원장의 '서울보증보험', '케이씨텍'). 매일 배치가 코스피·코스닥 전 종목으로 마스터를 채우면 해결된다.
- **'차트 분석' 문구:** 경향 화면의 사례 차트(종목·매매일 전 12주, 화면에는 매매일 뒤 1주까지) 자체를 두세 줄로 설명한다 (`service/chart_comment.py`).
  차트에서 숫자(12주 등락, 최고가 대비 위치, 이평선 배열, 달마다 등락, 급락 구간)를 뽑아 **로컬 LLM**에 넘기고,
  답에 넘긴 값에 없는 % 숫자나 전망·추천 표현이 있으면 버리고 규칙 문장을 쓴다. Vercel·GitHub Actions에는 LLM이 없으므로
  시연 계좌 문구는 PC에서 만들어 Supabase에 저장한다 (매일 배치가 다시 분석해도 같은 사례면 LLM 문장을 그대로 옮김):
  ```powershell
  ollama pull exaone3.5:7.8b          # 처음 한 번 (다른 모델: $env:CHART_LLM_MODEL = "qwen2.5:7b")
  $env:SUPABASE_URL = "..."; $env:SUPABASE_SECRET_KEY = "..."
  python -m service.cli comments      # 이미 있는 사례는 건너뜀, 다시 만들기: --force
  ```
  업로드한 원장은 규칙 문장. `CHART_LLM_URL`(OpenAI 호환 주소)을 Vercel 환경변수에 넣으면 거기로 부른다 (40초 안에서만).
- **경향 화면 버튼:** Figma에는 다음 화면으로 가는 버튼이 없어서, 아래에 '다음 경향 보기 / 내 영웅 확인하기' 버튼을 붙였다.
