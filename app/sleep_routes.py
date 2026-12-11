import math
import re

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.ollama_client import choose_reply_style
from app.sleep_service import summarize_sleep_records

router = APIRouter()


class SleepPeriod(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slept_at: AwareDatetime
    woke_at: AwareDatetime


class SleepChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=250)
    periods: list[SleepPeriod]


def summarize(periods: list[SleepPeriod]):
    try:
        return summarize_sleep_records([(period.slept_at, period.woke_at) for period in periods])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/internal/sleep-summary", include_in_schema=False)
def calculate_sleep_summary(periods: list[SleepPeriod], response: Response):
    """요청으로 받은 시각만 계산한다."""
    summary = summarize(periods)
    response.headers["Cache-Control"] = "no-store"
    return {"average_minutes": summary.average_minutes, "recorded_days": summary.recorded_days}


def supports_recent_sleep(question: str) -> bool:
    compact = "".join(question.split())
    days = re.findall(r"(?:최근|지난)([0-9]+)일", compact)
    return (
        bool(compact)
        and any(word in compact for word in ("수면", "잠", "잤", "기상", "취침"))
        and all(day == "7" for day in days)
        and not any(word in compact for word in ("어제", "어젯밤", "오늘", "내일", "이번주", "지난주", "한달", "등록", "삭제", "수정"))
    )


@router.post("/internal/sleep-chat", include_in_schema=False)
def answer_sleep_question(request: SleepChatRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if not supports_recent_sleep(request.question):
        return {"answer": "지금은 최근 7일 수면 요약, 오늘·내일의 전체 일정 또는 첫 일정, 이번 주·다음 주·이번 달·다음 달 일정과 날짜나 기간을 지정한 일정, 다음 일정과 제목으로 찾는 가장 가까운 일정을 알려줄 수 있어요.", "mode": "unsupported"}

    summary = summarize(request.periods)
    if summary.average_minutes is None:
        return {"answer": "최근 7일간 수면 기록이 없어요. · 0일 기록", "mode": "empty"}

    # 달력의 Math.round와 같은 방식으로 분 단위에서 반올림한다.
    minutes = math.floor(summary.average_minutes + 0.5)
    hours, remainder = divmod(minutes, 60)
    answer = f"최근 7일 평균 수면시간은 {hours}시간 {remainder}분이고, {summary.recorded_days}일 기록했어요."
    style = choose_reply_style(minutes, summary.recorded_days)
    if style == "explain":
        answer += " 평균에는 기록이 있는 날만 들어갔어요."
    return {"answer": answer, "mode": "ollama" if style else "calculated"}
