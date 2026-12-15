# 파일 역할 — Spring Boot가 보낸 일정을 챗봇에서 읽기 좋은 날짜와 시간 표현으로 정리한다.
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.sleep_service import KST

router = APIRouter()


class ScheduleEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    starts_at: AwareDatetime


class UpcomingSchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keyword: str | None = None
    limit: Literal[1, 3]
    events: list[ScheduleEvent]


class DaySchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: date
    day_offset: Literal[-1, 0, 1] = 1
    first_only: bool
    keyword: str | None = None
    events: list[ScheduleEvent]


class ScheduleRange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start_date: date
    end_date: date
    first_only: bool = False
    keyword: str | None = None
    events: list[ScheduleEvent]


class WeekSchedule(ScheduleRange):
    week_offset: Literal[0, 1] = 0


class MonthSchedule(ScheduleRange):
    month_offset: Literal[0, 1] = 0


def korean_time(value: datetime) -> str:
    start = value.astimezone(KST)
    half = "오전" if start.hour < 12 else "오후"
    hour = start.hour % 12 or 12
    minute = f" {start.minute}분" if start.minute else ""
    return f"{half} {hour}시{minute}"


def schedule_line(event: ScheduleEvent) -> str:
    return f"{korean_time(event.starts_at)} · {' '.join(event.title.split())}"


def schedule_datetime(value: datetime) -> str:
    start = value.astimezone(KST)
    return f"{start.year}년 {start.month}월 {start.day}일 {korean_time(start)}"


# Spring Boot가 조회한 일정과 요청 개수를 받아 가까운 일정의 답변을 만든다.
@router.post("/internal/upcoming-schedule", include_in_schema=False)
def answer_upcoming_schedule(schedule: UpcomingSchedule, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if not schedule.events:
        answer = (
            f"지금부터 시작하는 일정 중 제목에 ‘{schedule.keyword}’이 들어간 일정이 없어요."
            if schedule.keyword else "지금부터 시작하는 일정이 없어요."
        )
    elif schedule.limit == 1:
        event = schedule.events[0]
        label = f"가장 가까운 ‘{schedule.keyword}’ 일정" if schedule.keyword else "다음 일정"
        answer = f"{label}은 {schedule_datetime(event.starts_at)} ‘{event.title}’이에요."
    else:
        lines = [
            f"{schedule_datetime(event.starts_at)} · {' '.join(event.title.split())}"
            for event in schedule.events
        ]
        answer = "\n".join([f"다음 일정 {len(lines)}건이에요.", *lines])
    return {"answer": answer, "mode": "schedule"}


@router.post("/internal/day-schedule", include_in_schema=False)
@router.post("/internal/tomorrow-schedule", include_in_schema=False)
def answer_day_schedule(schedule: DaySchedule, response: Response):
    """Spring Boot가 시간순으로 조회한 일정으로 답변을 구성한다."""
    response.headers["Cache-Control"] = "no-store"
    day = f"{schedule.date.month}월 {schedule.date.day}일"
    if schedule.day_offset != -1:
        label = "오늘" if schedule.day_offset == 0 else "내일"
        day = f"{label}({day})"
    if not schedule.events:
        answer = (
            f"{day}에 제목에 ‘{schedule.keyword}’이 들어간 일정이 없어요."
            if schedule.keyword else f"{day} 시작하는 일정이 없어요."
        )
    elif schedule.first_only:
        event = schedule.events[0]
        answer = f"{day} 첫 일정은 {korean_time(event.starts_at)} ‘{event.title}’이에요."
    else:
        lines = [schedule_line(event) for event in schedule.events]
        answer = f"{day} 일정 {len(lines)}건이에요.\n" + "\n".join(lines)
    return {"answer": answer, "mode": "schedule"}



@router.post("/internal/week-schedule", include_in_schema=False)
def answer_week_schedule(schedule: WeekSchedule, response: Response):
    response.headers["Cache-Control"] = "no-store"
    label = "다음 주" if schedule.week_offset == 1 else "이번 주"
    return answer_schedule_range(schedule, label)


@router.post("/internal/month-schedule", include_in_schema=False)
def answer_month_schedule(schedule: MonthSchedule, response: Response):
    response.headers["Cache-Control"] = "no-store"
    label = "다음 달" if schedule.month_offset == 1 else "이번 달"
    return answer_schedule_range(schedule, label)


@router.post("/internal/date-range-schedule", include_in_schema=False)
def answer_date_range_schedule(schedule: ScheduleRange, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return answer_schedule_range(schedule, "지정 기간")


# 여러 날을 답할 때는 날짜별로 묶어 각 날짜에 해당하는 일정을 표시한다.
def answer_schedule_range(schedule: ScheduleRange, label: str):
    if not schedule.events:
        answer = (
            f"{label}에 제목에 ‘{schedule.keyword}’이 들어간 일정이 없어요."
            if schedule.keyword else f"{label}에 시작하는 일정이 없어요."
        )
        return {"answer": answer, "mode": "schedule"}
    if schedule.first_only:
        event = schedule.events[0]
        day = event.starts_at.astimezone(KST).date()
        answer = f"{label} 첫 일정은 {day.month}월 {day.day}일 {korean_time(event.starts_at)} ‘{event.title}’이에요."
        return {"answer": answer, "mode": "schedule"}

    # Spring Boot에서 시간순으로 받은 일정을 한국 시간의 시작 날짜로 묶는다.
    by_date: dict[date, list[str]] = {}
    for event in schedule.events:
        day = event.starts_at.astimezone(KST).date()
        by_date.setdefault(day, []).append(schedule_line(event))

    start, end = schedule.start_date, schedule.end_date
    show_year = start.year != end.year
    start_text = f"{start.month}월 {start.day}일"
    end_text = f"{end.month}월 {end.day}일"
    if show_year:
        start_text = f"{start.year}년 {start_text}"
        end_text = f"{end.year}년 {end_text}"
    sections = [f"{label} 일정 · {start_text}~{end_text}"]
    for day, lines in by_date.items():
        weekday = "월화수목금토일"[day.weekday()]
        day_text = f"{day.month}월 {day.day}일 ({weekday})"
        if show_year:
            day_text = f"{day.year}년 {day_text}"
        sections.append("\n".join([day_text, *lines]))

    return {"answer": "\n\n".join(sections), "mode": "schedule"}
