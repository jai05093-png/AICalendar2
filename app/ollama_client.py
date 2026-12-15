# 파일 역할 — 로컬 Ollama에 안내 문구 선택을 요청하고 결과를 읽는다. 연결이 실패하면 호출한 코드가 기본 문구를 쓸 수 있다.
"""로컬 Ollama의 답변 표현 선택을 호출한다."""

import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen


# 수면 평균과 기록 일수는 이미 계산된 값이다. Ollama에는 안내 문구의 유형 선택을 맡긴다.
def choose_reply_style(average_minutes: int, recorded_days: int) -> str | None:
    return _choose_style(
        "수면 기록 요약을 보여줄 말투를 골라라. "
        "기록이 3일 미만이면 explain을 선택해 기록 일수 안내를 덧붙인다. "
        "그 외에는 brief를 선택한다. JSON으로 style만 반환한다.",
        f"최근 7일 평균: {average_minutes}분, 기록 일수: {recorded_days}일",
    )


def choose_week_comparison_style(
    current_minutes: int, current_days: int, previous_minutes: int, previous_days: int, difference: int
) -> str | None:
    return _choose_style(
        "두 주의 수면 평균을 비교하는 안내 방식을 골라라. "
        "두 주의 기록 일수가 다르거나 어느 한 주가 3일 미만이면 explain을 선택해 "
        "기록이 있는 날만 비교했다는 안내를 덧붙인다. "
        "그 외에는 brief를 선택한다. JSON으로 style만 반환한다.",
        f"이번 주: {current_minutes}분, {current_days}일. "
        f"지난주: {previous_minutes}분, {previous_days}일. 이번 주에서 지난주를 뺀 차이: {difference}분.",
    )


def _choose_style(instructions: str, facts: str) -> str | None:
    model = os.environ.get("OLLAMA_MODEL", "gemma3:4b")
    base_url = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": facts},
        ],
        "format": {
            "type": "object",
            "properties": {"style": {"type": "string", "enum": ["brief", "explain"]}},
            "required": ["style"],
            "additionalProperties": False,
        },
        "options": {"temperature": 0, "num_predict": 24, "num_ctx": 1024},
    }
    request = Request(
        base_url + "/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=35) as response:
            model_answer = json.loads(response.read())["message"]["content"]
        style = json.loads(model_answer)["style"]
        return style if style in ("brief", "explain") else None
    except (URLError, OSError, ValueError, KeyError, TypeError):
        # 모델이 꺼져 있거나 예상 응답을 주지 않으면 계산된 요약만 보여준다.
        return None
