# 2025년 기부·답례품 실적 분석 보고서 시스템

> 최초 작성일: 2025년 1월
> 최종 수정일: 2026년 3월
> 상태: 기획 완료 / 개발 진행 중

---

## 1. 프로젝트 개요

### 목적
샘플 데이터 기반으로 **채팅 인터페이스 + 보고서 자동 생성** 기능을 구현하여 시연하는 시스템

### 핵심 컨셉
```
채팅으로 보고서 구성 선택
    → 보고서 생성
        → 섹션별 테이블 + 시각화 + AI 설명
            → 우클릭으로 섹션 편집
                → PDF / 엑셀 다운로드
```

### 개발 환경
```
- 로컬 환경에서 개발 및 시연 (폐쇄망 아님)
- 실제 DB 연동 없음 → 샘플 데이터 사용
- 기능 시현 목적
- 개발자 1인 (혼자 풀스택, 추후 팀 협업 가능성 있음)
- docker-compose로 프론트/백엔드 구조 분리
```

---

## 2. 기술 스택

| 구분 | 기술 | 비고 |
|------|------|------|
| **프론트엔드** | Next.js 14 (App Router) + TypeScript | Tailwind CSS, lucide-react |
| **백엔드** | FastAPI (Python) | REST API, uv + pyproject.toml |
| **시각화** | Plotly (Python) + Plotly.js (React) | |
| **AI** | OpenRouter (GPT 5.2) via litellm | 상용 LLM |
| **컨테이너** | Docker + docker-compose | 프론트/백엔드 분리 |
| **데이터** | 샘플 데이터 (CSV 파일, pandas 로드) | DB 연동 없음 |

---

## 3. 주요 기능 정의

### 기능 1 - 메인 페이지 (채팅 인터페이스)
```
- 기본 화면은 채팅 UI
- AI가 보고서 형식을 제안 (클릭 가능한 카드 형태로 목차 표시)
- 사용자가 채팅으로 제외할 섹션 선택
- 구성 확정 후 [보고서 생성] 버튼 클릭
```

### 기능 2 - 보고서 생성 및 렌더링
```
- 생성 버튼 클릭 시 섹션별로 순차 로딩
- 첫 섹션 완료 즉시 화면에 표시 (사용자가 읽는 동안 나머지 백그라운드 로딩)
- 각 섹션 구성:
    ┌─────────────────────────┐
    │ 섹션 제목               │
    ├─────────────────────────┤
    │ 테이블 (데이터)          │
    ├─────────────────────────┤
    │ 시각화 (Plotly 차트)    │
    ├─────────────────────────┤
    │ AI 설명 텍스트          │
    └─────────────────────────┘
- 테이블+차트 먼저 표시 → AI 설명은 로딩 후 채워넣기
```

### 기능 3 - 섹션 편집
```
- 플로팅 버튼(✦) 클릭 → 편집 모드 진입
- 섹션 클릭 → 파란 테두리 선택 + AI 입력창 등장
- ⋮ 메뉴: 내용 수정 / 내용 추가 / 하위 내용 삭제
- 편집 가능 항목:
    - 테이블 수치 직접 수정
    - AI 설명 텍스트 수정
- 편집 후 [재생성] 클릭:
    - 수정된 테이블 데이터 기반으로 Plotly 차트 자동 갱신
    - AI 설명 LLM 재호출로 재생성
```

### 기능 4 - 다운로드
```
- PDF 다운로드: 보고서 전체 (방식 미정)
- 엑셀 다운로드: 테이블 데이터 (범위/구성 미정)
```

---

## 4. 보고서 섹션 구조 (7개 대분류)

```
1. 요약 (Executive Summary)    - KPI 카드 + 핵심 수치 하이라이트 + 경고
2. 기부 통계                    - 기부 업체 총괄 테이블 + 차트
3. 단위별 통계                  - 단위별 데이터
4. 포인트 통계                  - 포인트 발생/사용 현황
5. 추가 및 보고 분석            - 추가 분석
6. 주요 이슈 및 개선사항        - 이슈 리스트
7. 상세 개선전략                - 전략 제안
```

> 참고: 기존 25개 세부 섹션(기부 15개, 답례품 8개, 포인트 2개)은
> 위 7개 대분류 내 서브섹션으로 필요 시 확장 가능

---

## 5. 시스템 아키텍처

### 전체 구조
```
┌─────────────────────────────────────────┐
│              로컬 환경                   │
│                                         │
│  ┌──────────────┐   ┌───────────────┐  │
│  │   Next.js    │   │   FastAPI     │  │
│  │  (프론트)    │◄──►  (백엔드)    │  │
│  │   :3000      │   │   :8000       │  │
│  └──────────────┘   └───────┬───────┘  │
│                             │          │
│                     ┌───────▼───────┐  │
│                     │  OpenRouter   │  │
│                     │ (GPT 5.2 via  │  │
│                     │   litellm)    │  │
│                     └───────────────┘  │
│                                         │
│         docker-compose로 통합 관리      │
└─────────────────────────────────────────┘
```

### docker-compose 구성
```yaml
services:
  frontend:    # Next.js 컨테이너 (:3000)
  backend:     # FastAPI 컨테이너 (:8000)

# 샘플 데이터(CSV) 사용 → DB 컨테이너 불필요
# OpenRouter API 사용 → SLM 컨테이너 불필요
```

---

## 6. API 설계

### 엔드포인트 구조
```
# 채팅
POST /chat                             → 채팅 메시지 처리 (보고서 구성 제안)

# 보고서
POST /report/generate                  → 보고서 생성 시작
GET  /report/sections                  → 목차 목록 반환

# 섹션 (테이블+차트 / AI설명 분리)
GET  /report/sections/{id}/data        → 테이블 + Plotly 차트 (빠름)
GET  /report/sections/{id}/ai          → AI 설명 텍스트 (느림, LLM 호출)
POST /report/sections/{id}/regenerate  → 편집 후 차트 + AI 재생성

# 다운로드
GET  /report/download/pdf              → PDF 다운로드
GET  /report/download/excel            → 엑셀 다운로드
```

### 테이블+차트 / AI설명 분리 이유
```
[한번에 주는 경우] ❌
  → LLM 응답 올 때까지 테이블/차트도 못 보여줌 (수 초 대기)
  → 하나 실패하면 전체 실패

[분리하는 경우] ✅
  → 1단계: 테이블 + 차트 먼저 표시 (빠름)
  → 2단계: AI 설명 자리 로딩 표시 → 완료 시 채워넣기
  → 사용자가 차트 보면서 자연스럽게 AI 설명 기다림
```

### 응답 스키마

**GET /report/sections/{id}/data**
```json
{
  "section_id": 4,
  "title": "(4) 시간대별 기부 건수",
  "table": {
    "headers": ["시간대", "기부건수(건)"],
    "rows": [
      [1, 16563],
      [2, 6133],
      [3, 3810]
    ]
  },
  "chart": {
    "type": "plotly_json",
    "data": { "← fig.to_json() 결과가 여기 들어감" }
  },
  "footnote": "온라인 기부 기능 시간은 01:00~23:30이며..."
}
```

**GET /report/sections/{id}/ai**
```json
{
  "section_id": 4,
  "ai_summary": "오전 12시에 기부 건수가 가장 높으며, 새벽 시간대에는 현저히 낮은 경향을 보입니다."
}
```

**POST /report/sections/{id}/regenerate 요청 바디**
```json
{
  "table": {
    "headers": ["시간대", "기부건수(건)"],
    "rows": [
      [1, 18000],
      [2, 7000]
    ]
  }
}
```

---

## 7. 주요 플로우

### 채팅 → 보고서 생성
```
1. 사용자: 채팅으로 보고서 구성 선택 (제외 섹션 지정)
2. [보고서 생성] 버튼 클릭
3. 백엔드: 섹션 1번부터 순서대로 처리
           샘플 데이터 로드 → Plotly 차트 생성 → LLM 호출(AI 설명)
4. 프론트: 섹션 완료될 때마다 순차 렌더링
           테이블 + 차트 먼저 표시 / AI 설명은 로딩 후 채워넣기
```

### 편집 → 재생성
```
1. 사용자: 플로팅 버튼(✦) 클릭 → 편집 모드 → 섹션 클릭 → ⋮ 메뉴
2. 테이블 수치 or AI 설명 텍스트 수정
3. [재생성] 클릭
4. 프론트 → 백엔드: 수정된 테이블 데이터 전송
5. 백엔드: 수정 데이터로 Plotly 차트 재생성 + LLM 재호출
6. 프론트: 새 차트 + AI 설명으로 교체
```

---

## 8. 프로젝트 디렉토리 구조

```
2em/
├── CLAUDE.md                          # 프로젝트 컨벤션 (AI용)
├── docker-compose.yml
├── .env                               # 공통 환경변수 (git 제외)
│
├── frontend/                          # Next.js 14 (App Router)
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   └── src/
│       ├── app/
│       │   ├── page.tsx               # 메인 홈
│       │   ├── chat/page.tsx          # 채팅 페이지
│       │   └── report/[id]/page.tsx   # 보고서 상세 뷰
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
│           ├── mockData.ts            # 목업 데이터 (Phase 1)
│           └── api.ts                 # 백엔드 API 클라이언트 (Phase 3)
│
└── backend/                           # FastAPI
    ├── Dockerfile
    ├── pyproject.toml                 # uv 패키지 관리
    ├── uv.lock
    └── app/
        ├── main.py                    # FastAPI 진입점
        ├── routers/
        │   ├── chat.py                # 채팅 라우터
        │   ├── report.py              # 보고서/섹션 라우터
        │   └── download.py            # 다운로드 라우터
        ├── services/
        │   ├── chart_service.py       # Plotly 차트 생성 로직
        │   ├── llm_service.py         # litellm → OpenRouter 호출
        │   └── report_service.py      # 보고서 생성 오케스트레이션
        ├── data/
        │   └── *.csv                  # 샘플 데이터 (CSV)
        └── schemas/
            └── report.py              # Pydantic v2 스키마
```

---

## 9. 개발 순서 (Frontend-first)

```
Phase 1 - 프론트엔드 (mockData 기반, 백엔드 없이 동작)
  □ Next.js 14 + TypeScript + Tailwind 프로젝트 세팅
  □ 메인 홈 페이지 (/, 입력창 + 상세검색 모달 + 템플릿 카드)
  □ 채팅 페이지 (/chat, 채팅 UI + 위자드 플로우)
  □ 보고서 상세 뷰 (/report/[id], KPI 카드 + 아코디언 섹션)
  □ 편집 기능 (섹션 선택 + AI 입력창 + 컨텍스트 메뉴)

Phase 2 - 백엔드 (FastAPI + litellm + CSV)
  □ FastAPI 프로젝트 세팅 (uv + pyproject.toml)
  □ CSV 샘플 데이터 설계 및 로드 (pandas)
  □ 섹션별 Plotly 차트 생성 함수
  □ API 엔드포인트 구현
  □ litellm → OpenRouter (GPT 5.2) 연동
  □ 섹션별 프롬프트 작성 및 튜닝

Phase 3 - 통합 + 마무리
  □ FE mockData → BE API 호출로 교체
  □ CORS 설정
  □ docker-compose 통합
  □ PDF / 엑셀 다운로드
  □ 에러 처리 및 최종 테스트
```

---

## 10. 주요 기술 결정 사항

| 항목 | 결정 | 이유 |
|------|------|------|
| FE 프레임워크 | Next.js 14 (App Router) + TypeScript | UI/UX 기획에 맞춤, 라우팅 내장 |
| 스타일링 | Tailwind CSS | 빠른 UI 구현, 디자인 시스템 컬러 적용 용이 |
| BE 패키지 관리 | uv + pyproject.toml | 모던 Python 패키지 관리 |
| LLM 클라이언트 | litellm → OpenRouter (GPT 5.2) | 프로바이더 변경 용이, 통합 인터페이스 |
| 샘플 데이터 | CSV 파일 + pandas | 수정 용이, 나중에 DB 전환 가능 |
| Plotly 전달 방식 | fig.to_json() → Plotly.js 렌더링 | 인터랙티브 차트, 편집 후 재생성 용이 |
| AI 응답 방식 | 일반 REST (스트리밍 없음) | 구현 단순, 시연용으로 충분 |
| 섹션 로딩 방식 | 테이블+차트 / AI설명 API 분리 | 빠른 첫 화면 표시, 자연스러운 UX |
| DB | 없음 (CSV 샘플 데이터) | 시연용 목적 |
| 개발 순서 | Frontend-first | 기획 확정 + mockData 준비됨, 시연용이므로 시각 우선 |

---

## 11. 환경변수

```bash
# .env (프로젝트 루트, git에 포함하지 않음)
OPENROUTER_API_KEY=your_key_here
LLM_MODEL=openai/gpt-5.2
BACKEND_PORT=8000
FRONTEND_PORT=3000
```
