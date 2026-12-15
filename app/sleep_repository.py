# 파일 역할 — Oracle에서 회원의 수면 기록을 읽는다. SQL의 기간 조건과 회원 조건을 확인할 때 읽는 파일이다.
from datetime import datetime

from app.database import connect


def read_sleep_records(
    user_id: int, start: datetime, end: datetime
) -> list[tuple[datetime, datetime]]:
    """회원의 기상 시각이 시작 이상, 종료 미만인 기록을 읽는다."""
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT TO_CHAR(slept_at, 'YYYY-MM-DD"T"HH24:MI:SS.FF6TZH:TZM'),
                   TO_CHAR(woke_at, 'YYYY-MM-DD"T"HH24:MI:SS.FF6TZH:TZM')
            FROM sleep_log
            WHERE user_id = :user_id
              AND woke_at >= TO_TIMESTAMP_TZ(:start_at, 'YYYY-MM-DD HH24:MI TZH:TZM')
              AND woke_at <  TO_TIMESTAMP_TZ(:end_at, 'YYYY-MM-DD HH24:MI TZH:TZM')
            ORDER BY woke_at
            """,
            user_id=user_id,
            start_at=start.isoformat(sep=" ", timespec="minutes"),
            end_at=end.isoformat(sep=" ", timespec="minutes"),
        )
        # 문자열로 전달받은 UTC 오프셋까지 datetime에 복원한다.
        return [
            (datetime.fromisoformat(slept), datetime.fromisoformat(woke))
            for slept, woke in cursor
        ]
