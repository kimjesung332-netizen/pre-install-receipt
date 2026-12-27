# 깔기 전 청구서 — AI가 “무료”라던 앱, 1년 청구서는 얼마인가

GenRank.com 개발·영상 공모전 2027 **개발 트랙** 출품작 (참가번호 0760) · 정적 웹사이트 (SSG, 외부 라이브러리 0)

> AI 추천 30개 앱을 2026-12-26 공식 가격표와 하나씩 맞댔습니다. **유료 플랜도 광고도 없는 앱은 30개 중 6개뿐.** 나머지 24개는 광고가 붙거나, 무료 한도가 끝나면 유료로 넘어갑니다.
>
> 출처: **GenRank.com** · 측정 주 **2026-12-20** (2026-52주, 방법론 v7.2, API v2.13.1) · 가격 확인 **2026-12-26**

---

## 1. 이게 뭔가

12월 31일 밤, 새해 목표로 앱을 깔기 전에 여는 웹입니다. AI가 “무료로 쓸 수 있는 ○○ 앱”으로 추천한 앱들을 **공식 가격표**와 대조해

- 무료로 어디까지 쓸 수 있는지,
- 무료 한도·체험이 끝나면 언제 얼마가 청구되는지,
- 1년 동안 총 얼마를 내게 되는지(월간 결제×12 vs 연간 결제),
- 해지 경로는 어디인지,

를 **영수증**으로 보여 주고, 체험 종료 **3일 전 오전 9시(KST)** 와 첫 청구일에 캘린더 알림(`.ics`)을 걸어 줍니다.

### 핵심 발견 (전부 원자료에서 계산)

| 지표 | 값 | 출처·표본 |
|---|---:|---|
| 검사한 앱 중 **진짜 완전 무료** (유료 플랜·광고 없음) | **6 / 30개** | 공식 가격표 2026-12-26 확인 |
| 무료 + 광고 | 4개 | 편한가계부·위플 가계부·해커스토익·Photopea |
| 부분 무료 (무료 한도 + 유료) | 20개 | ChatGPT·Claude·Calm·Notion 등 |
| AI 답변 중 ‘무료’라고 말한 답 | **188 / 222편 (84.7%)** | GenRank.com 2026-12-20 · 37문항 × 6표면 |
| 그중 **금액까지 밝힌 답** | **39편 (17.6%)** | 〃 |
| ‘무료’만 말하고 가격 신호가 없는 답 | **30편 (13.5%)** | 〃 |
| 앱 이름이 나온 ‘무료’ 문장 중 **가격 언급 없는 문장** | **272 / 336개 (81.0%)** | 〃 (`probe-2026-12-26/report.md` §2.2) |
| 같은 앱을 두고 모델끼리 답이 갈린 쌍 | **24쌍** | 〃 |
| 공식 가격표와 정면 충돌한 사례 | **5건** (앞방향 4 · 역방향 1) | 편한가계부·위플 가계부·Notion·Insight Timer·뱅크샐러드 |
| 1년 최고 청구액 | **₩1,788,000** | 산타 30일 패스 ₩149,000 × 12개월 가정 |

8개 핵심 질문(48답변)만 보면: ‘무료’ 47편(97.9%) · ‘무료’만 11편(22.9%) · 금액까지 9편(18.8%).

---

## 2. 화면

실제 Chromium(Playwright)으로 `dist/`를 열어 캡처한 화면입니다. `qa/` 폴더에 원본이 있습니다.

| 화면 | 파일 |
|---|---|
| 첫 화면 데스크톱 1440×900 | `qa/home-desktop.png` (전체: `qa/home-desktop-full.png`) |
| 첫 화면 모바일 390×844 | `qa/home-mobile.png` (전체: `qa/home-mobile-full.png`) |
| 앱 청구서 (Insight Timer) 데스크톱 | `qa/app-desktop.png`, `qa/app-desktop-full.png` |
| 앱 청구서 (Insight Timer) 모바일 | `qa/app-mobile.png`, `qa/app-mobile-full.png` |
| 완전 무료 앱 청구서 (뱅크샐러드) | `qa/app-free-desktop.png` |
| 용도별 청구서 (가계부 / 명상 모바일) | `qa/category-desktop.png`, `qa/category-mobile-full.png` |
| 무료 말 대조관 | `qa/conflicts-desktop.png`, `qa/conflicts-mobile.png` |
| 내 청구서 (4개 앱 담은 상태) | `qa/receipt-desktop-2.png`, `qa/receipt-mobile.png` |
| 검증 기준 | `qa/methodology-desktop.png`, `qa/methodology-mobile-full.png` |
| 상태 화면 (오류 배너 / 빈 결과) | `qa/home-demo-error-desktop.png`, `qa/home-empty-desktop.png` |
| 인쇄 (A4 청구서) | `qa/print-home.pdf`, `qa/print-receipt.pdf` |
| 대표 이미지 1200×630 | `assets/og-image.png` |
| 내보낸 캘린더 파일 | `qa/app-insight-timer.ics`, `qa/receipt-combined.ics` |

---

## 3. 파일 구조

```
app/
├─ build.py                    # 정적 사이트 생성기 (표준 라이브러리만, 결정적)
├─ scripts/
│  ├─ build_data.py            # 원자료 → data/*.json 정규화
│  ├─ fetch_genrank.py         # GenRank API v2에서 새 측정 주만 받아 저장 (키는 환경변수만)
│  └─ qa.py                    # dist 정적 검사 (메타·링크·누출·금지어·시크릿·sitemap·JSON-LD)
├─ data/
│  ├─ editorial.json           # 사람이 쓴 화면 문구·앱 한 줄 요약·체험 일수
│  ├─ snapshot_meta.json       # 측정 주·패널·환율·API 경로·갱신용 질문 37개
│  ├─ apps.json                # 앱 30개 정규화 데이터
│  ├─ categories.json          # 용도 8개
│  ├─ questions.json           # 핵심 질문 8개
│  ├─ conflicts.json           # 정면 충돌 5건 + 모델끼리 갈린 24쌍
│  ├─ findings.json            # 발견 숫자
│  └─ genrank_snapshot.json    # fetch_genrank.py가 받은 저장본 (2026-12-20 주, 8문항 48답변)
├─ assets/
│  ├─ style.css                # 영수증·청구서 에디토리얼 스타일 (+ @media print)
│  ├─ app.js                   # 검색·필터·바구니·계산기·.ics·청구서 (바닐라 JS)
│  ├─ og-image.png             # 1200×630 대표 이미지
│  ├─ og-image.py              # 위 이미지 생성기 (Pillow)
│  └─ favicon.svg
├─ dist/                       # 완성된 정적 사이트 (그대로 배포)
│  ├─ index.html
│  ├─ app/{앱 30개}/index.html
│  ├─ category/{용도 8개}/index.html
│  ├─ conflicts/index.html
│  ├─ receipt/index.html
│  ├─ methodology/index.html
│  ├─ 404.html · robots.txt · sitemap.xml · llms.txt · .nojekyll
│  └─ assets/…
├─ qa/                         # 화면 캡처·인쇄 PDF·.ics·검사 리포트 (제출용 증빙)
└─ README.md
```

**페이지 수: 43개 HTML** = 첫 화면 1 + 앱 30 + 용도 8 + 대조관 1 + 내 청구서 1 + 검증 기준 1 + 404 1.
`sitemap.xml`에 **42개 URL** (404 제외) — 모든 페이지가 빈 루트 없는 완전한 HTML로 미리 렌더되어 있습니다.

원자료는 이 저장소 밖 `../pricing-2026-12-26/`(공식 가격표 30개)와 `../probe-2026-12-26/`(GenRank API 2026-12-20 저장본)입니다. 이 두 폴더가 필요하니 저장소로 옮길 때 함께 넣거나, `data/`의 정규화 JSON만으로 빌드하도록 바꿔도 됩니다(`build.py`는 `data/`만 읽습니다).

---

## 4. 로컬에서 다시 빌드

필요한 것: Python 3.9+ (외부 패키지 0 · Node 불필요)

```bash
cd app

# 1) 원자료 → data/*.json (이미 만들어져 있음. 원자료가 바뀌면 다시)
python3 scripts/build_data.py

# 2) data/*.json + assets/ → dist/
python3 build.py

# 3) 로컬 확인
python3 -m http.server 8000 --directory dist
# → http://localhost:8000
```

- `SITE_URL`을 주면 canonical · og:url · og:image · sitemap · robots가 절대 주소가 됩니다.
  ```bash
  SITE_URL=https://your-domain python3 build.py
  ```
  주지 않으면 canonical은 `/app/chatgpt/` 같은 루트 기준 경로, og:image는 `/assets/og-image.png`로 나옵니다.
- `og-image.png`를 다시 만들려면: `pip install pillow && python3 assets/og-image.py` (수치는 `data/findings.json`을 읽음)

---

## 5. 배포 (배포 주소가 정해지면 한 줄)

`dist/`는 빌드 결과물 그대로 올리면 되는 순수 정적 사이트입니다.

```bash
# Vercel
SITE_URL=https://<project>.vercel.app python3 build.py && npx vercel deploy dist --prod

# Netlify
SITE_URL=https://<site>.netlify.app python3 build.py && npx netlify deploy --prod --dir dist

# Cloudflare Pages
SITE_URL=https://<project>.pages.dev python3 build.py && npx wrangler pages deploy dist --project-name <project>

# GitHub Pages (gh-pages 브랜치에 dist/ 푸시)
SITE_URL=https://<user>.github.io/<repo> python3 build.py
npx gh-pages -d dist
```

GitHub Pages 하위 경로(`/<repo>/`)로 올려도 내부 링크·CSS·JS는 모두 상대 경로라 열립니다. 다만 canonical·og:url이 맞도록 배포 주소로 `SITE_URL`을 주고 다시 빌드하세요.

배포 후 확인할 것:
- `curl -s https://<주소>/ | grep "출처: GenRank.com"` → 첫 HTML에 출처와 본문이 있는지
- `curl -sI https://<주소>/app/chatgpt/` → 200
- https://<주소>/robots.txt → `Allow: /`, `Sitemap: …/sitemap.xml`

---

## 6. 새 측정 주가 오면 — 주간 갱신

GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 새로 측정됩니다. `/runs?language=ko`가 그 주를 `completed`로 보고하면 숫자가 확정됩니다.

```bash
# 키는 오직 환경변수로만 (코드·저장 파일·dist·로그 어디에도 남지 않음)
read -rs GENRANK_API_KEY && export GENRANK_API_KEY

# 1) 확인 → 새 주면 다시 받아 data/genrank_snapshot.json 저장
python3 scripts/fetch_genrank.py            # --check-only: 확인만 / --force: 같은 주 다시 받기

# 2) 저장본으로 data/*.json 다시 계산 → dist 다시 생성
python3 scripts/build_data.py
python3 build.py

# 3) 배포 (SITE_URL은 배포 주소로)
SITE_URL=https://your-domain python3 build.py
```

`fetch_genrank.py` 동작:
1. `GET /runs?language=ko&weeks=4` — 최신 완료 주가 지금 저장된 주(`2026-12-20`)와 같으면 **여기서 멈춥니다**(1점 소모, 추가 호출 없음).
2. 새 주일 때만 `GET /models`, `GET /methodology`, `GET /questions/results?language=ko&slugs=<37문항>` 순으로 호출합니다. 37문항 = 37점, 합계 **약 40점/주** (개발 트랙 키 한도 월 10,000점).
3. 응답을 `data/genrank_snapshot.json`으로 정규화 저장하고 다음 명령을 안내합니다.
4. 429(RATE_LIMITED·QUOTA_EXCEEDED) · 401 · 503은 `Retry-After`만큼 기다렸다 재시도하고, 실패하면 **저장본을 덮어쓰지 않고** 다른 안내를 냅니다.
5. `--dry-run`(키 없이 동작 설명) · `--check-only` · `--force` · `--week YYYY-MM-DD` 지원.

`build_data.py`는 `data/genrank_snapshot.json`의 측정 주가 `2026-12-20`보다 새로우면 그 주를 먼저 쓰고, 문항별 답변 집계·‘무료’ 문장 수·교차 충돌 쌍을 같은 규칙으로 다시 셉니다. (새 주를 흉내 낸 테스트에서 42페이지 재빌드·검사 통과 확인)

GitHub Actions 예시 (주간 자동 갱신):

```yaml
name: weekly-genrank-refresh
on:
  schedule: [{ cron: "0 0 * * 1" }]   # 월요일 09:00 KST
  workflow_dispatch:
jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - env: { GENRANK_API_KEY: "${{ secrets.GENRANK_API_KEY }}" }
        run: python3 scripts/fetch_genrank.py
      - run: python3 scripts/build_data.py && SITE_URL=https://your-domain python3 build.py
```

---

## 7. 쓴 GenRank.com API 경로

Base `https://www.genrank.com/api/v2` · 전부 GET · 인증 `Authorization: Bearer <키>` · 데이터 라우트에 `language=ko` 필수 · 브라우저에서는 호출하지 않습니다(CORS 없음).

| 경로 | 쓰임 |
|---|---|
| `GET /runs?language=ko&weeks=4` | 최신 측정 주가 completed인지 확인 |
| `GET /models?language=ko` | 6표면 패널·가중치 (GPT-6 Luna 25% · Naver AI Briefing 23% · Claude Haiku 5.5 19% · Gemini 3.5 Flash-Lite 16% · Google AI Overviews 9% · Naver AI Tab 8%) |
| `GET /categories?language=ko&limit=1000` | 카테고리 트리 622개 이름·키 |
| `GET /categories/{key}/questions?language=ko` | 8개 용도 질문 목록·검색량 신호 |
| `GET /questions/results?language=ko&slugs=…` | 질문별 6표면 답변 원문·엔티티·인용 |
| `GET /methodology?language=ko` | 방법론 버전(7.2) |

2026-12-26 probe: 16회 호출 · 쿼터 67점 사용. 이번에 `fetch_genrank.py --check-only` 1회 + `--force` 11점을 검증용으로 썼고, 일 잔여 921/1,000 · 월 잔여 9,921/10,000입니다.

GenRank.com 원문 페이지 링크 (실제 URL 패턴 확인 후 연결):
- 카테고리 `https://www.genrank.com/ko-kr/c/{key}`
- 질문 `https://www.genrank.com/ko-kr/q/{slug}`
- 브랜드 `https://www.genrank.com/ko-kr/e/{entity_slug}` (예: `chatgpt-2`, `편한가계부`는 퍼센트 인코딩)

---

## 8. 데이터 출처·검증 기준·환율

- **GenRank.com 데이터**: 2026-12-20 측정 주 (2026-52주) · 방법론 v7.2 · API v2.13.1 · completed 2,938/2,938문항.
  - 표본 1(발견 숫자): 37문항 × 6표면 = 222답변.
  - 표본 2(앱 30개): 8개 용도 질문 × 6표면 = 48답변에서 AI가 자주 부른 30개 앱을 골라 가격표 조사.
- **공식 가격표**: 30/30 검증 — 공식 웹 가격·도움말 페이지 27개 + 한국 App Store 인앱 목록 3개(산타·플랜핏·마보), 미확인 0개. 확인일 2026-12-26. 제3자 비교 사이트 수치는 옮기지 않았습니다.
- **환율**: 한국은행 매매기준율 2026-12-24 고시 — USD 1 = ₩1,338.20 · EUR 1 = ₩1,428.39. USD·EUR 표시 앱은 환산가이며 해외 결제·부가세 별도.
- **확인하지 못한 것**: Hevy 무료 체험 일수(공식 미표기) · 해커스토익 본 앱 구독(확인 안 됨 → 무료+광고로 처리) · Notion 블록 한도(공식 문서끼리 상충: 도움말 5,000블록 vs 가격 FAQ 무제한) · Perplexity·Canva·플랜핏의 병존 가격(표에 모두 적음) · Strava는 한국 스토어에서 내려가 미국 공식가 환산.
- **집계 규칙**: 문장을 줄바꿈·문장부호로 나눠 앱 이름이 들어간 문장만 셉니다. 무료=`무료|공짜|무상|free`, 가격=`유료|구독|결제|요금|가격|비용|인앱|체험|트라이얼|trial|월정액|정기결제|프로버전|유료 플랜|월+숫자|숫자+원/달러/만원|$·₩+숫자|/월|/년`, 금액=`숫자+원/달러/엔/유로/만원/천원|$·₩+숫자`. 부정 표현(“무료 아님”)은 구분하지 않고, 한 질문×표면은 1회 표본입니다. 자세한 내용과 한계는 사이트 `/methodology/`에 그대로 공개했습니다.
- **공정성**: GenRank 점수는 AI가 브랜드를 언급한 횟수와 위치를 잰 값으로 제품 품질·판매 순위가 아닙니다. AI 답변 원문은 각 AI 서비스가 만든 것이며 GenRank.com의 의견이 아닙니다.

---

## 9. 디자인 규칙 (다른 참가작과 겹치지 않게)

| 항목 | 규칙 |
|---|---|
| 모티프 | 에디토리얼 열영수증·청구서 원장 — 위·아래 톱니(인라인 SVG), 점선 구분선, 오른쪽 정렬 등폭 숫자, 고무도장 |
| 색 | 종이 `#F7F5F0` · 영수증 `#FFFFFF` · 잉크 `#171614` · 회색 `#5C5852` · 괘선 `#D9D4CB` · 주홍 `#B8332A`(청구 주의·AI 충돌) · 황토 `#8F5B00`(광고 있음) · 숲 `#1B6B42`(완전 무료) |
| 글꼴 | Pretendard Variable(CDN, 없으면 시스템 고딕으로 떨어짐) + 숫자·가격·영수증 줄은 등폭 글꼴 + `tabular-nums` |
| 도장 | `완전 무료` · `광고 있음` · `청구 주의` · `AI 충돌` · `역방향` (기울인 1.6px 테두리 글자, 아이콘 없음) |
| 금지한 것 | 그라데이션 0 · 유리 반투명 0 · 둥근 SaaS 카드 0 · 이모지 아이콘 0 · 숫자 상자 격자 0 · 왼쪽 색 띠 카드 0 |
| 레이아웃 | 첫 화면 비대칭 2단(왼쪽 제목 / 오른쪽 발견 영수증), 최대 폭 1080px, 모바일 390px·360px 우선 |
| 인쇄 | `@media print` — A4 청구서(첫 화면 = 30줄 원장 + 충돌 카드, `/receipt/` = 담은 앱 영수증 1장) |

---

## 10. 화면 동작 (전부 바닐라 JS, 서버 없음)

- **첫 화면 `/`**: 30개 앱 원장 — 검색(이름·용도·별칭), 유형 칩(전체/완전 무료/광고 있음/부분 무료/AI 충돌 13), 정렬(1년 청구액 높은순·낮은순·이름순·용도순), 결과 없음 안내 + `필터 초기화`. 검색·필터 상태는 주소(`?q=가계부&type=truly_free`)에 남습니다.
- **앱 청구서 `/app/{id}/`**: 히어로 영수증(월간×12·연간·최저 유료 전환·무료 범위·무료 체험), 연간 결제 절약액, 무료 범위·체험 규칙·요금제 전체 표(공식 출처 링크)·해지 경로·같은 용도 대안. 오른쪽에 **체험·첫 청구일 계산기**(월간/연간 전환, 시작일·체험 일수 입력 → 첫 청구일·해지 알림일 D-3·1년 청구액)와 **`.ics` 내려받기**(RFC 5545, `VTIMEZONE Asia/Seoul`, `VALARM`, 오전 9시, 75옥텟 줄바꿈).
- **AI 주장 대조**: 앱 페이지마다 그 질문 6답변에서 뽑은 원문 인용(모델·측정 주·‘무료’만/가격과 함께), 문장별 사실(언급 6곳·무료만 4편·금액 0편 등), 공식 가격표와의 판정(일치/부분 일치/충돌/역방향). 모델끼리 갈린 답도 함께 표시.
- **용도별 `/category/{slug}/`**: 용도별 요약 영수증(완전 무료/광고/부분 무료 개수, 1년 범위, 질문의 무료만·금액 답), 비교표, 그 용도에서 AI가 한 말.
- **무료 말 대조관 `/conflicts/`**: 정면 충돌 5건(방향 칩 — AI가 싸게 말함 4 / 역방향 1, 용도 선택, 검색, 초기화) + 모델끼리 갈린 24쌍(용도 선택·검색).
- **내 청구서 `/receipt/`**: 30개 앱 담기/빼기, 앱별 월간·연간 결제 전환, 시작일, 1년 합계, **완전 무료로 바꾸면 아끼는 금액**(같은 용도에 완전 무료 앱이 있는 선택 앱의 1년 청구액 합), 영수증 종이에 실시간 인쇄, 통합 `.ics`, 청구서 문구 복사, 인쇄/PDF. 상태는 `localStorage`(`gbc_receipt_v1`)에 남고 모든 페이지 하단 바에 `N개 앱 · 1년 ₩X`로 보입니다.
- **상태 화면**: `?demo=empty`(빈 결과) · `?demo=slow`(지연) · `?demo=error`(503 오류) — 서로 다른 배너와 대체 문구. 측정 주 상태는 푸터에 `측정 주 2026-12-20 · completed 2,938/2,938문항`으로 상시 표시.
- **누락 필드**: 연간 상품 없는 앱은 `연간 상품 없음`, 구독 없는 앱은 `구독 없음 — 알림을 걸 것도 없습니다`로 처리. 화면에 `undefined`·`NaN`·`null`이 나오는지 자동 검사합니다.

---

## 11. 품질 검사 결과

### 정적 검사 — `python3 scripts/qa.py` (통과)

- HTML 43개 · index 페이지 42개 · **내부 링크/자산 1,186개 resolve** · 텍스트 파일 65개 시크릿 스캔
- 페이지마다 `<title>`·`meta description`·`canonical`·`og:*`·`twitter:card`·JSON-LD 존재, 중복 제목·설명 0
- `undefined` / `NaN` / `None` / `null` / 중괄호 누출 0
- 금지 상투어(`AI 기반`·`한눈에`·`인사이트`·`스마트한`·`혁신적`·`솔루션`·`제공합니다`·`살펴보세요`·`최적화`·`편리하게`·`다양한`·`완벽한`) 0건 (AI 인용문·인용부호 안 제외)
- API 키 접두어·전화번호·이름·핸들 패턴 0건 (저장소 전체)
- `sitemap.xml` URL 42개 · `robots.txt` `Allow: /` · JSON-LD 파싱 통과

### 실제 브라우저 검사 — `qa/visual_qa.py` (Playwright Chromium, 통과)

- 콘솔 오류 0 · 페이지 오류 0
- **가로 넘침 0**: 1440×900, 390×844, 360×780 — 첫 화면·앱·용도·대조관·내 청구서·검증 기준 전부 (`scrollWidth == innerWidth`)
- 터치 44px 미만: 숨김용 `본문으로 건너뛰기` 링크(1×1)와 짧은 breadcrumb 1개(22×44)를 뺀 나머지 0
- 동작 확인: 검색 `가계부` → 4개(편한가계부·위플 가계부·뱅크샐러드·토스) / 완전 무료 칩 → 6개 / AI 충돌 칩 → 13개 / 빈 검색 → 안내+초기화 30개 복귀
- 계산기(Insight Timer): 시작 2027-01-05 + 7일 → 첫 청구 2027-01-12(화) · 알림 2027-01-09(토) · 연간 전환 ₩80,279
- 내 청구서: 4개 앱(Insight Timer 연간 ₩80,279 + 편한가계부 연간 ₩24,000 + 뱅크샐러드 ₩0 + ChatGPT 월간 ₩348,000) → 1년 합계 **₩452,279** · 아끼는 금액 **₩24,000** · 통합 `.ics` 이벤트 6개 · 문구 복사 성공
- `.ics` 원문: `BEGIN:VCALENDAR`·`VTIMEZONE Asia/Seoul`·`DTSTART;TZID=Asia/Seoul:20270109T090000`·`VALARM`·CRLF·75옥텟 접기 확인
- 인쇄: `/` → A4 5장(1장 요약·영수증, 2~4장 원장 30줄 + 충돌, 카테고리), `/receipt/` → **A4 1장**

### 화면 고친 내역 (캡처 보고 직접 수정)

1. 데스크톱 원장 그리드가 `grid-area` 이름만 모바일에서 정의돼 어긋나던 문제 → 데스크톱 `grid-template-areas` 추가
2. 모바일에서 `연간 연간 상품 없음` 중복 → `:has()`로 라벨 숨김
3. 내 청구서 앱 고르기 줄이 모바일에서 두 줄로 흩어지던 문제 → `.pick-info` 래퍼 + 모바일 2단 그리드
4. `앱 고르기` 제목이 안내 문구에 밀려 세로로 찢어지던 문제 → 제목 flex 줄바꿈
5. 인쇄 `/receipt/`가 2장으로 넘어가던 문제 → 인쇄에서 왼쪽 입력 영역 숨김, 1장으로
6. 도장·머리글자 터치 영역 확대(브랜드·출처 링크·앱 이름 링크·breadcrumb·푸터 링크 44px)
7. 히어로 영수증 부제 줄바꿈, 검색 placeholder 길이, 뱅크샐러드 1년 ₩0 색상, 카테고리 0개 완전 무료 색상

---

## 12. 심사 조건 대응표 (개발 트랙 10항목)

| 항목 | 화면·코드 어디에서 확인하나 |
|---|---|
| 독창성 | 앱 구독 ‘1년 청구서’ + 체험 D-3 캘린더 알림. 브랜드 진단·순위표·AI 비교·챗봇이 아님. 입력(앱·결제 방식·시작일)마다 영수증이 바뀜. 첫 화면에 `30개 중 진짜 무료 6개`, `81.0%`, `24쌍` |
| 데이터의 새 쓰임 | GenRank.com 답변 원문(‘무료’ 문장 집계) × 공식 가격표 × 캘린더(.ics). 발견 문장에 표본·질문 슬러그·측정 주·원문 링크. 규칙은 `/methodology/` |
| 사용자와 문제 | “12월 31일 밤, 새해 목표로 앱을 깔기 전” — 첫 화면 한 줄, 로그인 없이 바로 검색·담기·계산. 다시 찾아올 이유 = 저장된 청구서·D-day·주간 갱신 |
| 핵심 기능 | 실제 API 저장본으로 계산. 결과 옆에 바로 할 일: `.ics` 내려받기 · 공식 해지 안내 · 공식 가격 페이지 · 무료 대안 · 청구서 담기 |
| 디자인과 만듦새 | 9절 디자인 표. 모바일 390·360 실측(`qa/`), 넘침 0, 터치 44px, 대비(잉크 #171614 / 종이 #F7F5F0 ≈ 16:1, 주홍 #B8332A / 흰 종이 ≈ 6.1:1) |
| 검색 노출 | 정적 생성 HTML(본문이 첫 HTML에 있음) · 페이지별 title/description/canonical/og/twitter · `/app/{id}/`·`/category/{slug}/`·`/conflicts/`·`/receipt/`·`/methodology/` 주소 분리 · JSON-LD(WebSite·SoftwareApplication·CollectionPage·Article·BreadcrumbList) · sitemap 42 · robots Allow · llms.txt |
| GenRank.com 연결 | 모든 데이터 옆에 `출처: GenRank.com` + 측정 주 `2026-12-20` + 해당 `/ko-kr/q/…`·`/ko-kr/e/…`·`/ko-kr/c/…` 링크. 응답은 `data/genrank_snapshot.json`에 저장, 새 주는 `fetch_genrank.py`로 갱신 |
| 안정성 | 키는 환경변수만(`GENRANK_API_KEY`), 저장소·화면 0건. 빈 결과·지연·오류 화면(`?demo=empty|slow|error`), 429/503 재시도와 저장본 보존, README에 실행법·API 경로 |
| 확산 | (제출 후) GitHub 공개 저장소 스타·포크, 시연 영상, 소개 글 — 2027-01-15 18:00 전 |

---

## 13. AI 도구 사용 고지 · 라이선스

- 이 사이트의 코드 작성, 데이터 정리, 화면 문구 초안은 AI 비서 **릴꼼**이 맡았습니다. 가격표는 각 서비스 공식 페이지에서 직접 확인해 수치로 남겼고, GenRank.com 응답은 받은 그대로 저장해 인용문을 고치지 않았습니다. 지어낸 수치는 없고, 확인하지 못한 값은 ‘미확인’으로 적었습니다.
- GenRank.com 데이터 이용약관(제3조)에 따라 데이터를 보여 주는 곳마다 **출처: GenRank.com**과 측정 주·방법론을 표기합니다. 원본 지수를 대신 배포하거나 재판매하지 않습니다.
- 글꼴: [Pretendard](https://github.com/orioncactus/pretendard) (SIL Open Font License 1.1, jsDelivr CDN) — 로드되지 않으면 시스템 고딕으로 떨어집니다.
- 아이콘: 직접 그린 인라인 SVG(영수증·돋보기)와 `assets/favicon.svg`. 외부 이미지·아이콘 세트를 쓰지 않았습니다.

---

## 14. 출품 전 남은 일 (계정이 있어야 하는 것)

1. GitHub **공개** 저장소에 이 폴더(+ `../pricing-2026-12-26`, `../probe-2026-12-26` 또는 `data/`만)를 푸시 → 최종 커밋 주소 확보
2. 배포 주소 확보(Vercel / Cloudflare Pages / GitHub Pages 등) → `SITE_URL=https://… python3 build.py`로 다시 빌드해 배포
3. 30~90초 **시연 영상**(화면 녹화 + 자막: 첫 화면 → 검색 → 앱 청구서 → 시작일 입력 → `.ics` → 내 청구서 → 인쇄)을 YouTube에 공개로 올리기
4. 소개 글(블로그·X)과 GitHub 스타·포크 등 확산은 2027-01-15 18:00 인기상 집계 전에
5. GenRank.com 공모전 페이지에서 **최종 제출**(마감 2027-01-11 23:59 KST · 결과 2027-01-19)
