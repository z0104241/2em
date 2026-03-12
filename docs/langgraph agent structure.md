# LangGraph Agent 추가 가이드

새 도메인 Agent를 추가할 때 수정/생성해야 하는 파일 및 코드 패턴 정리.

---

## 파일 구조

```
api/workflows/agents/
│
├── graphs/
│   ├── __init__.py              ← [수정 2] GraphRegistry에 그래프 등록
│   ├── common/                  ← 공통 유틸 (checkpointer, llm, search 등) - 재사용
│   │
│   ├── smes/                    ← 기존 예시 (참고용)
│   │   ├── __init__.py
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── events.py
│   │   ├── prompts_v2.py
│   │   └── nodes/
│   │       ├── __init__.py
│   │       ├── input.py
│   │       ├── clarify.py
│   │       ├── filters.py
│   │       ├── search.py
│   │       └── output.py
│   │
│   └── {my_agent}/              ← [생성 1] 새 도메인 폴더
│       ├── __init__.py
│       ├── graph.py
│       ├── state.py
│       └── nodes/
│           ├── __init__.py
│           └── (노드 파일들)
│
├── clients/
│   └── langgraph_agent.py       ← [수정 3] graph_name 분기 추가
│
└── factory.py                   ← 수정 불필요
```

---

## 수정/생성 파일 상세

### [생성 1-A] `graphs/{my_agent}/state.py`

```python
from typing import List, Optional, Any, Dict, Literal, Annotated, Sequence
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class MyAgentState(TypedDict, total=False):
    # ── 필수 공통 필드 (LangGraphAgent._build_initial_state에서 주입) ──
    messages: Annotated[Sequence[BaseMessage], add_messages]
    query: str
    mode: Literal["search", "chat"]
    session_id: str
    message_id: str
    tenant_id: str
    user_id: Optional[str]
    agent_id: str
    agent_name: str
    vs_id: str
    model_config: Dict[str, Any]
    prompt_config: Dict[str, Any]
    litellm_config: Dict[str, Any]
    config: Dict[str, Any]
    events: List[Dict[str, Any]]   # ← 스트리밍 이벤트 (필수!)

    # ── 도메인별 커스텀 필드 ──
    response: str
    sources: List[Dict[str, Any]]
    error: Optional[str]
    # ... 필요한 필드 추가
```

> **주의:** `events` 필드는 반드시 포함해야 합니다.  
> `LangGraphAgent.run_graph()`가 각 노드의 `state_update["events"]`를 읽어 스트리밍 이벤트를 전송합니다.

---

### [생성 1-B] `graphs/{my_agent}/graph.py`

```python
from langgraph.graph import StateGraph, END, START
from .state import MyAgentState
from .nodes import my_node_a, my_node_b


def build_my_agent_graph(checkpointer=None):
    builder = StateGraph(MyAgentState)

    # 노드 추가
    builder.add_node("node_a", my_node_a)
    builder.add_node("node_b", my_node_b)

    # 엣지 정의
    builder.add_edge(START, "node_a")
    builder.add_edge("node_a", "node_b")
    builder.add_edge("node_b", END)

    return builder.compile(checkpointer=checkpointer, name="my_agent")


# LangGraph Studio 인식용 export (변수명 graph로 고정)
graph = build_my_agent_graph()


def get_graph():
    return graph
```

---

### [생성 1-C] `graphs/{my_agent}/__init__.py`

```python
from .graph import graph, get_graph
from .state import MyAgentState

__all__ = ["graph", "get_graph", "MyAgentState"]
```

---

### [생성 1-D] `graphs/{my_agent}/nodes/__init__.py`

```python
from .my_node_a import my_node_a
from .my_node_b import my_node_b

__all__ = ["my_node_a", "my_node_b"]
```

---

### [생성 1-E] 노드 기본 패턴 (`nodes/my_node_a.py`)

```python
from ..state import MyAgentState


async def my_node_a(state: MyAgentState) -> dict:
    """노드 설명"""
    events = list(state.get("events", []))

    # 비즈니스 로직 ...

    # 스트리밍 상태 이벤트 emit (optional)
    events.append({
        "type": "status",
        "message_id": state.get("message_id"),
        "session_id": state.get("session_id"),
        "status": "processing",
        "content": "처리 중...",
    })

    return {
        "some_field": "value",
        "events": events,  # ← 누적 리스트로 반환
    }
```

> **규칙:**
> - 노드는 **변경된 필드만 dict로 반환** (State 전체 반환 X)
> - `events`는 누적 리스트 (`list(state.get("events", [])) + [new_event]`)

---

### [수정 2] `graphs/__init__.py` — GraphRegistry 등록

```python
@classmethod
def _load_graphs(cls):
    if cls._loaded:
        return

    try:
        from .smes import graph as smes_graph
        cls._graphs["smes"] = smes_graph
    except ImportError as e:
        logging.getLogger(__name__).warning(f"Failed to load smes graph: {e}")

    # ↓↓↓ 새 그래프 추가 ↓↓↓
    try:
        from .my_agent import graph as my_agent_graph
        cls._graphs["my_agent"] = my_agent_graph
    except ImportError as e:
        logging.getLogger(__name__).warning(f"Failed to load my_agent graph: {e}")

    cls._loaded = True
```

---

### [수정 3] `clients/langgraph_agent.py` — `_ensure_graph_compiled()` 분기 추가

```python
async def _ensure_graph_compiled(self):
    # ... (기존 코드)

    if self.graph_name == "smes":
        from ..graphs.smes.graph import build_smes_graph
        self._graph = build_smes_graph(checkpointer=self._checkpointer)

    # ↓↓↓ 새 그래프 추가 ↓↓↓
    elif self.graph_name == "my_agent":
        from ..graphs.my_agent.graph import build_my_agent_graph
        self._graph = build_my_agent_graph(checkpointer=self._checkpointer)

    else:
        raise ValueError(f"Graph '{self.graph_name}' not found")
```

---

### [DB] `agents` 테이블 INSERT

```sql
INSERT INTO agents (
  agent_id, name, description, domain,
  model_id, vectorstore_id, config, is_active, tenant_id
) VALUES (
  'my-agent-001',
  '내 에이전트',
  '에이전트 설명 (라우터가 이 필드로 판단)',
  'my_domain',
  'gpt-4o',
  'vs-xxxxx',    -- RAG 불필요 시 NULL
  '{
    "use_langgraph": true,
    "graph_name": "my_agent"
  }',
  true,
  'tenant-id'
);
```

---

## 체크리스트 요약

| # | 파일 | 작업 |
|---|------|------|
| 1 | `graphs/{my_agent}/state.py` | 🆕 State TypedDict 정의 (`events` 필드 포함) |
| 2 | `graphs/{my_agent}/graph.py` | 🆕 `build_*_graph()` + `graph = ...` export |
| 3 | `graphs/{my_agent}/__init__.py` | 🆕 `graph`, `get_graph`, State re-export |
| 4 | `graphs/{my_agent}/nodes/__init__.py` | 🆕 노드 함수 re-export |
| 5 | `graphs/{my_agent}/nodes/*.py` | 🆕 노드 구현 (dict 반환, events 누적) |
| 6 | `graphs/__init__.py` | ✏️ `GraphRegistry._load_graphs()`에 등록 |
| 7 | `clients/langgraph_agent.py` | ✏️ `_ensure_graph_compiled()`에 `elif` 추가 |
| 8 | `agents` DB 테이블 | 🗄️ `use_langgraph: true`, `graph_name: "my_agent"` INSERT |

---

## 흐름 요약

```
[DB agents 테이블]
  use_langgraph: true
  graph_name: "my_agent"
        ↓
[factory.py] create_agent()
        ↓ (use_langgraph=true 감지)
[LangGraphAgent] _ensure_graph_compiled()
        ↓ (graph_name == "my_agent")
[graphs/my_agent/graph.py] build_my_agent_graph(checkpointer)
        ↓ (astream)
[nodes] parse_input → ... → generate → END
```
