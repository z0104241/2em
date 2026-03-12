# 고향사랑 e음 - LangGraph 채팅 에이전트 아키텍처

> 작성일: 2026-03-11
> 상태: 설계 확정 / 구현 준비

---

## 1. 파일 구조 (도메인별)

```
backend/
├── pyproject.toml
├── app/
│   ├── main.py                              ← FastAPI 앱 + CORS + 라우터 등록
│   ├── config.py                            ← 환경변수, LLM 설정
│   │
│   ├── core/                                ← 공통 인프라
│   │   ├── __init__.py
│   │   ├── llm.py                           ← litellm 래퍼 (동기/비동기/스트리밍)
│   │   ├── sse.py                           ← SSE 헬퍼 (EventSourceResponse)
│   │   └── prompts.py                       ← 시스템 프롬프트 모음
│   │
│   ├── chat/                                ← 채팅 도메인
│   │   ├── __init__.py
│   │   ├── router.py                        ← POST /api/v1/chat (SSE 스트리밍)
│   │   ├── schemas.py                       ← ChatRequest, AIResponse
│   │   └── graph/                           ← LangGraph 에이전트
│   │       ├── __init__.py
│   │       ├── state.py                     ← ReportAgentState
│   │       ├── graph.py                     ← StateGraph 빌드 + 컴파일
│   │       ├── templates.py                 ← 보고서 템플릿 3종
│   │       └── nodes/
│   │           ├── __init__.py
│   │           ├── guardrail.py
│   │           ├── intent_classifier.py
│   │           ├── report_wizard.py
│   │           ├── custom_query.py
│   │           ├── section_editor.py
│   │           ├── general_chat.py
│   │           └── response_formatter.py
│   │
│   ├── report/                              ← 보고서 도메인
│   │   ├── __init__.py
│   │   ├── router.py                        ← 섹션 data/ai(SSE)/재생성/목차
│   │   ├── schemas.py                       ← SectionDataResponse, SectionAiResponse
│   │   ├── data_service.py                  ← CSV 로드 + 25개 섹션 테이블
│   │   ├── chart_service.py                 ← Plotly 차트 생성
│   │   └── report_service.py                ← 오케스트레이션
│   │
│   ├── download/                            ← 다운로드 도메인
│   │   ├── __init__.py
│   │   └── router.py                        ← 엑셀/PDF 다운로드
│   │
│   └── data/                                ← 샘플 데이터 (CSV)
│       ├── donation_stats.csv
│       ├── gift_stats.csv
│       └── point_stats.csv
```

### 기존 → 도메인 이동 매핑
| 기존 | 이동 후 |
|------|--------|
| `routers/chat.py` | `chat/router.py` |
| `routers/report.py` | `report/router.py` |
| `routers/download.py` | `download/router.py` |
| `schemas/report.py` | `chat/schemas.py` + `report/schemas.py` |
| `services/llm_service.py` | `core/llm.py` |
| `services/data_service.py` | `report/data_service.py` |
| `services/chart_service.py` | `report/chart_service.py` |
| `services/report_service.py` | `report/report_service.py` |

---

## 2. SSE 스트리밍 설계

### 2-1. 적용 대상

| 엔드포인트 | 스트리밍 방식 | 이벤트 타입 |
|-----------|-------------|-----------|
| `POST /api/v1/chat` | SSE | `status`, `text_delta`, `wizard`, `report_card`, `analysis`, `blocked`, `done` |
| `GET /api/v1/report/sections/{id}/ai` | SSE | `text_delta`, `done` |

### 2-2. SSE 이벤트 포맷

```
event: {event_type}
data: {json_payload}

```

#### 채팅 SSE 이벤트 플로우 예시

```
# 가드레일 통과 → 의도 분류 중
event: status
data: {"step": "intent_classifier", "message": "질문을 분석하고 있습니다..."}

# 의도: 고정형 보고서 → 위자드 반환
event: wizard
data: {"step": "template_select", "title": "보고서 양식을 선택해주세요", "progress": "1/4", "options": [...]}

event: done
data: {}
```

```
# 의도: 커스텀 분석 → 스트리밍 텍스트
event: status
data: {"step": "custom_query", "message": "데이터를 분석하고 있습니다..."}

event: text_delta
data: {"content": "2024년 대비 "}

event: text_delta
data: {"content": "2025년 기부금은 "}

event: text_delta
data: {"content": "23.4% 증가하였습니다."}

event: analysis
data: {"table": {...}, "chart": {...}}

event: done
data: {}
```

```
# 의도: 차단
event: blocked
data: {"message": "해당 요청은 보고서 분석 시스템의 지원 범위에 포함되지 않습니다."}

event: done
data: {}
```

#### 보고서 AI 요약 SSE 이벤트 플로우

```
event: text_delta
data: {"content": "오전 9~12시에 "}

event: text_delta
data: {"content": "기부 건수가 가장 높으며, "}

event: text_delta
data: {"content": "새벽 시간대에는 현저히 낮은 경향을 보입니다."}

event: done
data: {}
```

### 2-3. core/sse.py 헬퍼

```python
import json
from typing import AsyncGenerator
from fastapi.responses import StreamingResponse

def sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

def sse_response(generator: AsyncGenerator) -> StreamingResponse:
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
```

### 2-4. core/llm.py 스트리밍

```python
async def stream_completion(messages, **kwargs) -> AsyncGenerator[str, None]:
    """litellm 스트리밍 → SSE text_delta 이벤트 생성."""
    response = await litellm.acompletion(
        model=LLM_MODEL,
        messages=messages,
        api_key=OPENROUTER_API_KEY,
        stream=True,
        **kwargs,
    )
    async for chunk in response:
        delta = chunk.choices[0].delta.content
        if delta:
            yield sse_event("text_delta", {"content": delta})
    yield sse_event("done", {})
```

---

## 3. State 설계

```python
# chat/graph/state.py

class ReportAgentState(TypedDict, total=False):
    # ── 대화 ──
    messages: Annotated[Sequence[BaseMessage], add_messages]
    user_input: str
    session_id: str
    events: list[dict[str, Any]]              # SSE 이벤트 누적

    # ── 의도 분류 ──
    intent: Literal[
        "fixed_report",
        "custom_query",
        "section_edit",
        "general_chat",
        "blocked",
    ]
    blocked_reason: Optional[str]

    # ── 보고서 설정 (고정형) ──
    report_template: Optional[str]            # "donation_gift" | "quarterly" | "regional"
    included_sections: list[str]
    excluded_sections: list[str]
    report_config: dict[str, Any]             # {period, region, detail_settings}
    wizard_step: Optional[str]                # "template_select"|"period"|"detail"|"confirm"|None
    wizard_options: Optional[list[dict]]

    # ── 커스텀 분석 ──
    query_result: Optional[dict[str, Any]]    # {table, chart}
    analysis_text: Optional[str]

    # ── 응답 ──
    response: dict[str, Any]                  # response_formatter 최종 조립
```

### State 규칙
- `messages`: `add_messages` 리듀서로 자동 누적
- `events`: 노드별로 `list(state.get("events", [])) + [new_event]`
- 노드는 **변경된 필드만 dict 반환**
- `included_sections` / `excluded_sections`: 세션간 누적 유지

---

## 4. 그래프 구조

```
                    ┌───────────┐
                    │   START   │
                    └─────┬─────┘
                          │
                          ▼
                 ┌────────────────┐
                 │   guardrail    │
                 └────────┬───────┘
                          │
                   ┌──────┴──────┐
                   │ is_blocked? │ conditional
                   └──┬───────┬──┘
                Yes   │       │ No
                      ▼       ▼
    ┌────────────────┐  ┌──────────────────┐
    │ response_      │  │ intent_classifier │
    │ formatter      │  └────────┬─────────┘
    │ (차단 응답)    │           │
    └──────┬─────────┘    ┌─────┴──────────────────┐
           │              │ route_by_intent         │ conditional
           │              └──┬──────┬──────┬────┬──┘
           │                 │      │      │    │
           │                 ▼      ▼      ▼    ▼
           │     ┌──────────┐┌──────┐┌─────┐┌──────┐
           │     │ report_  ││custom││sect-││ gene-│
           │     │ wizard   ││_query││ion_ ││ ral_ │
           │     │          ││      ││edit ││ chat │
           │     └────┬─────┘└──┬───┘└──┬──┘└──┬───┘
           │          │         │       │      │
           │          └─────────┴───────┴──────┘
           │                       │
           │                       ▼
           │             ┌──────────────────┐
           └────────────▶│ response_formatter│
                         └────────┬─────────┘
                                  │
                                  ▼
                              ┌───────┐
                              │  END  │
                              └───────┘
```

---

## 5. 노드 상세

### 5-1. guardrail

```python
async def guardrail_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))
    events.append({"type": "status", "step": "guardrail", "message": "안전성 검사 중..."})

    # LLM 호출: 차단 여부 판단 (JSON 응답)
    result = await llm_json(GUARDRAIL_PROMPT, state["user_input"])
    # result = {"blocked": true/false, "reason": "..."}

    if result["blocked"]:
        return {
            "intent": "blocked",
            "blocked_reason": result["reason"],
            "events": events,
        }
    return {"events": events}
```

### 5-2. intent_classifier

```python
async def intent_classifier_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))
    events.append({"type": "status", "step": "intent_classifier", "message": "질문을 분석하고 있습니다..."})

    # 위자드 진행 중이면 fixed_report 유지
    if state.get("wizard_step"):
        return {"intent": "fixed_report", "events": events}

    # LLM 호출: 의도 분류 (few-shot + JSON 응답)
    result = await llm_json(INTENT_PROMPT, state["user_input"], state["messages"][-4:])
    # result = {"intent": "fixed_report" | "custom_query" | ...}

    return {"intent": result["intent"], "events": events}
```

### 5-3. report_wizard

```python
async def report_wizard_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))
    wizard_step = state.get("wizard_step")
    user_input = state["user_input"]

    # 위자드 단계별 처리
    if wizard_step is None:
        # 첫 진입 → 템플릿 선택
        return {
            "wizard_step": "template_select",
            "wizard_options": [
                {"id": "donation_gift", "label": "기부·답례품 실적 분석 보고서", "description": "전체 25개 섹션"},
                {"id": "quarterly", "label": "분기별 실적 요약 보고서", "description": "핵심 8개 섹션"},
                {"id": "regional", "label": "지역별 비교 분석 보고서", "description": "지역 6개 섹션"},
            ],
            "events": events,
        }

    elif wizard_step == "template_select":
        # 템플릿 선택 완료 → 기간 설정
        template_id = user_input  # FE에서 선택한 option id
        template = REPORT_TEMPLATES[template_id]
        return {
            "report_template": template_id,
            "included_sections": template["default_sections"],
            "wizard_step": "period",
            "wizard_options": [...],
            "events": events,
        }

    elif wizard_step == "period":
        # 기간 선택 → 세부설정
        return {
            "report_config": {**state.get("report_config", {}), "period": user_input},
            "wizard_step": "detail",
            "wizard_options": [...],
            "events": events,
        }

    elif wizard_step == "detail":
        # 세부설정 → 목차 확인
        return {
            "report_config": {**state.get("report_config", {}), "detail": user_input},
            "wizard_step": "confirm",
            "wizard_options": None,  # confirm은 목차 리스트 표시
            "events": events,
        }

    elif wizard_step == "confirm":
        # 확인 → 보고서 생성 완료
        return {
            "wizard_step": None,
            "events": events,
        }

    return {"events": events}
```

### 5-4. custom_query

```python
async def custom_query_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))
    events.append({"type": "status", "step": "custom_query", "message": "데이터를 분석하고 있습니다..."})

    # 1. LLM으로 질의 파싱 → 필요한 데이터 결정
    parse_result = await llm_json(QUERY_PARSE_PROMPT, state["user_input"])

    # 2. data_service에서 데이터 조회
    table_data = get_section_table(parse_result["section_id"])

    # 3. chart_service로 시각화
    chart = create_chart(parse_result["section_id"], table_data)

    # 4. LLM 스트리밍 분석 (events에 text_delta 누적)
    analysis_chunks = []
    async for chunk in stream_completion_raw(
        ANALYSIS_PROMPT.format(query=state["user_input"], data=table_data)
    ):
        analysis_chunks.append(chunk)
        events.append({"type": "text_delta", "content": chunk})

    return {
        "query_result": {"table": table_data, "chart": chart},
        "analysis_text": "".join(analysis_chunks),
        "events": events,
    }
```

### 5-5. section_editor

```python
async def section_editor_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))

    # LLM으로 편집 의도 파싱
    result = await llm_json(SECTION_EDIT_PROMPT, state["user_input"])
    # result = {"action": "exclude"|"include", "section_ids": ["p-1","p-2"]}

    included = list(state.get("included_sections", []))
    excluded = list(state.get("excluded_sections", []))

    if result["action"] == "exclude":
        for sid in result["section_ids"]:
            if sid in included:
                included.remove(sid)
            if sid not in excluded:
                excluded.append(sid)
    elif result["action"] == "include":
        for sid in result["section_ids"]:
            if sid not in included:
                included.append(sid)
            if sid in excluded:
                excluded.remove(sid)

    return {
        "included_sections": included,
        "excluded_sections": excluded,
        "events": events,
    }
```

### 5-6. general_chat

```python
async def general_chat_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))

    # LLM 스트리밍 응답
    async for chunk in stream_completion_raw(state["user_input"], state["messages"]):
        events.append({"type": "text_delta", "content": chunk})

    return {"events": events}
```

### 5-7. response_formatter

```python
async def response_formatter_node(state: ReportAgentState) -> dict:
    events = list(state.get("events", []))
    intent = state.get("intent", "general_chat")

    response: dict[str, Any] = {"type": intent}

    if intent == "blocked":
        response = {"type": "blocked", "blockedMessage": state.get("blocked_reason", "")}

    elif intent == "fixed_report":
        ws = state.get("wizard_step")
        if ws:
            response = {
                "type": "wizard",
                "wizard": {
                    "step": ws,
                    "title": WIZARD_TITLES.get(ws, ""),
                    "progress": WIZARD_PROGRESS.get(ws, ""),
                    "options": state.get("wizard_options"),
                },
            }
        else:
            # 생성 완료
            response = {
                "type": "report_card",
                "reportCard": {
                    "title": REPORT_TEMPLATES[state["report_template"]]["name"],
                    "reportId": "1",
                    "template": state["report_template"],
                    "sectionCount": len(state.get("included_sections", [])),
                    "sections": state.get("included_sections", []),
                },
            }

    elif intent == "custom_query":
        qr = state.get("query_result")
        response = {
            "type": "analysis",
            "analysis": {
                "text": state.get("analysis_text", ""),
                "table": qr.get("table") if qr else None,
                "chart": qr.get("chart") if qr else None,
            },
        }

    elif intent == "section_edit":
        response = {
            "type": "section_update",
            "sectionUpdate": {
                "included": state.get("included_sections", []),
                "excluded": state.get("excluded_sections", []),
            },
        }

    # general_chat → text_delta가 이미 events에 포함됨
    # response_formatter는 type만 설정

    events.append({"type": "done"})
    return {"response": response, "events": events}
```

---

## 6. 보고서 템플릿 (3종)

```python
REPORT_TEMPLATES = {
    "donation_gift": {
        "name": "기부·답례품 실적 분석 보고서",
        "description": "기부통계 15개 + 답례품통계 8개 + 포인트통계 2개 (전체 25개 섹션)",
        "default_sections": ["d-1","d-2","d-3","d-4","d-5","d-6","d-7","d-8",
                             "d-9","d-10","d-11","d-12","d-13","d-14","d-15",
                             "g-1","g-2","g-3","g-4","g-5","g-6","g-7","g-8",
                             "p-1","p-2"],
    },
    "quarterly": {
        "name": "분기별 실적 요약 보고서",
        "description": "핵심 지표 중심의 간결한 분기 보고서 (8개 섹션)",
        "default_sections": ["d-1","d-2","d-5","d-12","g-1","g-3","p-1","p-2"],
    },
    "regional": {
        "name": "지역별 비교 분석 보고서",
        "description": "지역·권역별 기부 현황 비교 분석 (6개 섹션)",
        "default_sections": ["d-1","d-10","d-11","d-13","d-14","g-1"],
    },
}
```

---

## 7. Conditional Edges

```python
def check_blocked(state: ReportAgentState) -> str:
    if state.get("intent") == "blocked":
        return "response_formatter"
    return "intent_classifier"

def route_by_intent(state: ReportAgentState) -> str:
    return {
        "fixed_report": "report_wizard",
        "custom_query":  "custom_query",
        "section_edit":  "section_editor",
        "general_chat":  "general_chat",
        "blocked":       "response_formatter",
    }.get(state.get("intent", "general_chat"), "general_chat")
```

---

## 8. 그래프 빌드

```python
def build_report_agent_graph(checkpointer=None):
    builder = StateGraph(ReportAgentState)

    builder.add_node("guardrail", guardrail_node)
    builder.add_node("intent_classifier", intent_classifier_node)
    builder.add_node("report_wizard", report_wizard_node)
    builder.add_node("custom_query", custom_query_node)
    builder.add_node("section_editor", section_editor_node)
    builder.add_node("general_chat", general_chat_node)
    builder.add_node("response_formatter", response_formatter_node)

    builder.add_edge(START, "guardrail")
    builder.add_conditional_edges("guardrail", check_blocked,
        {"response_formatter": "response_formatter",
         "intent_classifier": "intent_classifier"})
    builder.add_conditional_edges("intent_classifier", route_by_intent,
        {"report_wizard": "report_wizard",
         "custom_query": "custom_query",
         "section_editor": "section_editor",
         "general_chat": "general_chat"})

    for node in ["report_wizard","custom_query","section_editor","general_chat"]:
        builder.add_edge(node, "response_formatter")
    builder.add_edge("response_formatter", END)

    return builder.compile(checkpointer=checkpointer, name="report_agent")
```

---

## 9. API 설계

### 채팅 (SSE)

```
POST /api/v1/chat
Content-Type: application/json
Accept: text/event-stream

Request:
{
  "message": "보고서 만들어줘",
  "session_id": "abc-123",
  "wizard_selection": null
}

Response: SSE stream
  event: status    → {"step": "guardrail", "message": "안전성 검사 중..."}
  event: status    → {"step": "intent_classifier", "message": "질문을 분석하고 있습니다..."}
  event: wizard    → {"step": "template_select", "title": "...", "options": [...]}
  event: done      → {}
```

### 보고서 AI 요약 (SSE)

```
GET /api/v1/report/sections/{id}/ai
Accept: text/event-stream

Response: SSE stream
  event: text_delta → {"content": "오전 9~12시에 "}
  event: text_delta → {"content": "기부 건수가 가장 높으며, "}
  event: done       → {}
```

### 보고서 데이터 (기존 REST, 변경 없음)

```
GET /api/v1/report/sections/{id}/data     → JSON
GET /api/v1/report/sections               → JSON
GET /api/v1/report/download/excel         → file
```

---

## 10. FE SSE 클라이언트

```typescript
// lib/api.ts

export async function streamChat(
  message: string,
  sessionId: string,
  wizardSelection: string | null,
  onEvent: (event: string, data: any) => void,
): Promise<void> {
  const res = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId, wizard_selection: wizardSelection }),
  });

  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    let currentEvent = "";
    for (const line of lines) {
      if (line.startsWith("event: ")) {
        currentEvent = line.slice(7);
      } else if (line.startsWith("data: ")) {
        const data = JSON.parse(line.slice(6));
        onEvent(currentEvent, data);
      }
    }
  }
}

export async function streamSectionAi(
  sectionId: string,
  onDelta: (text: string) => void,
): Promise<void> {
  const res = await fetch(`${API_BASE}/report/sections/${sectionId}/ai`);
  // 동일한 SSE 파싱 로직
  ...
}
```

---

## 11. 구현 순서

```
Step 1: 패키지 + 도메인 폴더 리팩토링
  → uv add langgraph langchain-core
  → 기존 파일을 도메인별 폴더로 이동
  → main.py 라우터 경로 수정

Step 2: core/ 구현
  → config.py, core/llm.py, core/sse.py, core/prompts.py

Step 3: chat/graph/ 구현
  → state.py, templates.py
  → nodes/ (guardrail → intent → wizard → custom → editor → chat → formatter)
  → graph.py

Step 4: chat/router.py (SSE)
  → LangGraph 호출 → events를 SSE로 스트리밍

Step 5: report/router.py (AI 요약 SSE)
  → GET /sections/{id}/ai → SSE 스트리밍으로 변경

Step 6: FE 리팩토링
  → lib/api.ts SSE 클라이언트
  → chat/page.tsx 동적 렌더링 (하드코딩 위자드 제거)
  → AccordionSection AI 요약 스트리밍

Step 7: 통합 테스트
```
