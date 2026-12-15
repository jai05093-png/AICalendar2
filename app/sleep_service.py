# 파일 역할 — 취침·기상 시각을 수면 분으로 바꾸고 기상일별 통계를 낸다. 집계 규칙을 확인하려면 summarize_sleep_records부터 보면 된다.
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone

from app.sleep_repository import read_sleep_records

KST = timezone(timedelta(hours=9))


def calculate_sleep_minutes(slept_at: datetime, woke_at: datetime) -> int:
    """취침부터 기상까지 실제로 흐른 시간을 분 단위로 계산한다."""
    if slept_at.utcoffset() is None or woke_at.utcoffset() is None:
        raise ValueError("취침·기상 시각에 시간대가 필요합니다.")

    elapsed = woke_at.astimezone(UTC) - slept_at.astimezone(UTC)
    if elapsed.total_seconds() <= 0:
        raise ValueError("기상 시각은 취침 시각보다 뒤여야 합니다.")

    # 하루가 바뀌어도 날짜를 포함한 전체 경과 시간을 사용한다.
    return int(elapsed.total_seconds() // 60)


@dataclass(frozen=True)
class SleepSummary:
    """기상일별 합계와 평균에 사용한 날짜 수다. 기록이 없으면 평균은 None이다."""

    daily_minutes: dict[date, int]
    recorded_days: int
    average_minutes: float | None


# 기상일이 같은 기록은 먼저 합산하고, 기록이 있는 날짜 수로 나눠 하루 평균을 구한다.
def summarize_sleep_records(records: list[tuple[datetime, datetime]]) -> SleepSummary:
    daily_minutes: dict[date, int] = {}
    for slept_at, woke_at in records:
        minutes = calculate_sleep_minutes(slept_at, woke_at)
        wake_date = woke_at.astimezone(KST).date()
        daily_minutes[wake_date] = daily_minutes.get(wake_date, 0) + minutes

    recorded_days = len(daily_minutes)
    average_minutes = sum(daily_minutes.values()) / recorded_days if recorded_days else None
    return SleepSummary(daily_minutes, recorded_days, average_minutes)


def get_recent_sleep_summary(user_id: int, through_date: date | None = None) -> SleepSummary:
    """오늘을 포함한 최근 7일의 수면 기록을 한국 시간으로 요약한다."""
    today = through_date if through_date is not None else datetime.now(KST).date()
    start = datetime.combine(today - timedelta(days=6), time.min, KST)
    end = datetime.combine(today + timedelta(days=1), time.min, KST)
    return summarize_sleep_records(read_sleep_records(user_id, start, end))
