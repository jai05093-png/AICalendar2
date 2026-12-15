# 파일 역할 — Spring Boot에 수면 요약과 주간 비교 응답을 돌려주는 API다. 수면 계산은 sleep_service.py를 호출한다.
from datetime import date, timedelta
import math
import re

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.ollama_client import choose_reply_style, choose_week_comparison_style
from app.sleep_service import KST, SleepSummary, summarize_sleep_records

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


# Spring Boot가 골라 보낸 기록을 받아 계산한다. 여기서 회원의 기록을 다시 조회하지 않는다.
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
        return {"answer": "지금은 최근 7일 수면 요약, 이번 주와 지난주 수면 비교, 오늘·내일의 전체 일정 또는 첫 일정, 이번 주·다음 주·이번 달·다음 달 일정과 날짜나 기간을 지정한 일정, 다음 일정과 제목으로 찾는 가장 가까운 일정을 알려줄 수 있어요.", "mode": "unsupported"}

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



class WeeklySleepRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    monday: date
    today: date
    periods: list[SleepPeriod]


def duration_text(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    return f"{hours}시간 {remainder}분" if hours else f"{remainder}분"


def average_line(label: str, summary: SleepSummary, minutes: int | None) -> str:
    if minutes is None:
        return f"{label} · 수면 기록 없음 (0일)"
    return f"{label} 평균 {duration_text(minutes)} · {summary.recorded_days}일 기록"


# 한국 시간의 기상일로 이번 주와 지난주 기록을 나누고 두 주의 평균을 비교한다.
@router.post("/internal/sleep-week-comparison", include_in_schema=False)
def compare_sleep_weeks(request: WeeklySleepRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.monday.weekday() != 0 or not 0 <= (request.today - request.monday).days < 7:
        raise HTTPException(status_code=400, detail="이번 주 월요일과 오늘 날짜를 확인해 주세요.")

    previous_monday = request.monday - timedelta(days=7)
    current, previous = [], []
    for period in request.periods:
        wake_date = period.woke_at.astimezone(KST).date()
        if request.monday <= wake_date <= request.today:
            current.append(period)
        elif previous_monday <= wake_date < request.monday:
            previous.append(period)

    this_week, last_week = summarize(current), summarize(previous)
    # 표시한 두 평균과 차이가 일치하도록 분 단위 반올림 후 비교한다.
    this_minutes = math.floor(this_week.average_minutes + 0.5) if this_week.average_minutes is not None else None
    last_minutes = math.floor(last_week.average_minutes + 0.5) if last_week.average_minutes is not None else None
    lines = [
        average_line("이번 주", this_week, this_minutes),
        average_line("지난주", last_week, last_minutes),
    ]
    if this_minutes is None or last_minutes is None:
        lines.append("두 주의 평균을 비교하기에는 수면 기록이 부족해요.")
        return {"answer": "\n".join(lines), "mode": "calculated"}

    difference = this_minutes - last_minutes
    if difference == 0:
        lines.append("두 주의 평균 수면시간이 같아요.")
    else:
        direction = "길어요" if difference > 0 else "짧아요"
        lines.append(f"이번 주가 지난주보다 평균 {duration_text(abs(difference))} {direction}.")
    style = choose_week_comparison_style(
        this_minutes, this_week.recorded_days, last_minutes, last_week.recorded_days, difference
    )
    if style == "explain":
        lines.append("각 주에서 기록이 있는 날만 평균에 포함했어요.")
    return {"answer": "\n".join(lines), "mode": "ollama" if style else "calculated"}
