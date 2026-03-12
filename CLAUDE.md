# 2em - 기부/답례품 실적 분석 보고서 AI 솔루션

## 프로젝트 요약
채팅 인터페이스로 보고서를 생성하고, 섹션별 AI 편집이 가능한 시연용 풀스택 웹 애플리케이션.

## 기술 스택

### Frontend
- **프레임워크**: Next.js 14 (App Router)
- **언어**: TypeScript
- **스타일링**: Tailwind CSS
- **아이콘**: lucide-react
- **차트**: Plotly.js
- **상태관리**: React useState / useReducer (전역 상태 불필요)
- **폰트**: Noto Sans KR
- **해상도**: 데스크탑 1280px 고정 (반응형 불필요)

### Backend
- **프레임워크**: FastAPI (Python)
- **패키지 관리**: uv + pyproject.toml
- **가상환경**: `source .venv/bin/activate`
- **LLM**: litellm → OpenRouter (GPT 5.2)
- **차트 생성**: Plotly (Python) → fig.to_json()
- **데이터**: CSV 파일 (pandas로 로드, DB 없음)

### Infra
- **컨테이너**: Docker + docker-compose
- **설정 관리**: .env (API 키, 모델명 등)

## 디렉토리 구조

```
2em/
├── CLAUDE.md
├── docker-compose.yml
├── .env                          # 공통 환경변수 (git 제외)
├── docs/
│   ├── project_overview.md       # 기획서
│   └── Publishing/               # UI/UX 기획 자료
│
├── frontend/                     # Next.js 14
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   └── src/
│       ├── app/
│       │   ├── page.tsx              # 메인 홈
│       │   ├── chat/page.tsx         # 채팅 페이지
│       │   └── report/[id]/page.tsx  # 보고서 상세
│       ├── components/
│       │   ├── layout/
│       │   │   ├── Sidebar.tsx
│       │   │   └── TopBar.tsx
│       │   └── ui/
│       │       ├── KpiCard.tsx
│       │       ├── AccordionSection.tsx
│       │       ├── ChatInput.tsx
│       │       ├── SectionMenu.tsx
│       │       └── WizardStep.tsx
│       └── lib/
│           ├── mockData.ts           # 목업 데이터 (Phase 1)
│           └── api.ts                # 백엔드 API 클라이언트 (Phase 3)
│
└── backend/                      # FastAPI
    ├── Dockerfile
    ├── pyproject.toml
    ├── uv.lock
    └── app/
        ├── main.py
        ├── routers/
        │   ├── chat.py
        │   ├── report.py
        │   └── download.py
        ├── services/
        │   ├── chart_service.py      # Plotly 차트 생성
        │   ├── llm_service.py        # litellm → OpenRouter 호출
        │   └── report_service.py     # 보고서 생성 오케스트레이션
        ├── data/
        │   └── *.csv                 # 샘플 데이터 (CSV)
        └── schemas/
            └── report.py             # Pydantic 스키마
```

## 개발 순서

```
Phase 1: Frontend (mockData 기반, 백엔드 없이 동작)
  → 메인 홈 → 채팅 + 위자드 → 보고서 뷰 → 편집 기능

Phase 2: Backend (FastAPI + litellm + CSV)
  → API 엔드포인트 → LLM 연동 → 차트 생성

Phase 3: 통합 (FE ↔ BE)
  → mockData → API 호출 교체 → docker-compose
```

## 디자인 시스템 (컬러)

```
Primary:    #1A4FBA
Secondary:  #3B7BF6
Accent:     #00C9A7
Background: #F4F6FB
Surface:    #FFFFFF
Text:       #1A1D23
TextSub:    #6B7280
Border:     #E5E7EB
Warning:    #FEF3C7
Success:    #10B981
```

## 보고서 섹션 구조 (7개 대분류)

1. 요약 (Executive Summary)
2. 기부 통계
3. 단위별 통계
4. 포인트 통계
5. 추가 및 보고 분석
6. 주요 이슈 및 개선사항
7. 상세 개선전략

## 환경변수 (.env)

```bash
# LLM 설정
OPENROUTER_API_KEY=your_key_here
LLM_MODEL=openai/gpt-5.2

# 서버 설정
BACKEND_PORT=8000
FRONTEND_PORT=3000
```

## 개발 컨벤션

### 공통
- 커밋 메시지: 한국어 허용, 간결하게
- 브랜치: main에서 직접 작업 (1인 개발)

### Frontend
- 컴포넌트: PascalCase (e.g., `KpiCard.tsx`)
- 페이지: Next.js App Router 규칙 (`page.tsx`)
- 스타일: Tailwind 유틸리티 클래스 우선
- 데이터 fetching: Phase 1은 mockData import, Phase 3에서 fetch로 교체

### Backend
- 패키지 설치: `uv add <package>`
- 가상환경 활성화: `source .venv/bin/activate`
- 라우터: `/api/v1/` prefix
- 스키마: Pydantic v2
- CSV 로드: pandas
- LLM 호출: litellm (OpenRouter provider)

## 참고 문서
- 기획서: `docs/project_overview.md`
- FE 구현 가이드: `Publishing/260310/FE_EXPLAIN.md`
- UI/UX 디자인: `Publishing/260310/보고서 생성 AI 솔루션_UIUX.pdf`
