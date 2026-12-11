"""로컬 Ollama의 답변 표현 선택을 호출한다."""

import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen


def choose_reply_style(average_minutes: int, recorded_days: int) -> str | None:
    model = os.environ.get("OLLAMA_MODEL", "gemma3:4b")
    base_url = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": (
                "수면 기록 요약을 보여줄 말투를 골라라. "
                "기록이 3일 미만이면 explain을 선택해 기록 일수 안내를 덧붙인다. "
                "그 외에는 brief를 선택한다. JSON으로 style만 반환한다."
            )},
            {"role": "user", "content": (
                f"최근 7일 평균: {average_minutes}분, 기록 일수: {recorded_days}일"
            )},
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
