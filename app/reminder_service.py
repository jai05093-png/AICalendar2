# 파일 역할 — 예약 시간이 지난 알림이 화면에 나타날 수 있도록 Oracle의 상태를 갱신한다.
import asyncio
import logging
from contextlib import suppress

import oracledb

from app.database import connect

logger = logging.getLogger("uvicorn.error")
POLL_SECONDS = 5


def advance_reminders() -> tuple[int, int]:
    """끝난 예약을 만료하고, 시간이 된 예약을 표시 가능 상태로 바꾼다."""
    with connect() as connection:
        connection.call_timeout = 4000
        with connection.cursor() as cursor:
            result = update_due_reminders(cursor)
        connection.commit()
        return result


# 예약 시각이 지난 알림의 상태를 바꾼다. 실제 알림 목록은 웹에서 조회한다.
def update_due_reminders(cursor: oracledb.Cursor) -> tuple[int, int]:
    """현재 Oracle 트랜잭션 안에서 알림 상태를 전환한다."""
    cursor.execute("""
        UPDATE event_reminder r SET status = 'EXPIRED'
        WHERE r.status IN ('PENDING', 'AVAILABLE')
          AND r.read_at IS NULL
          AND EXISTS (
              SELECT 1 FROM calendar_event e
              WHERE e.event_id = r.event_id AND e.ends_at <= SYSTIMESTAMP
          )
    """)
    expired = cursor.rowcount
    cursor.execute("""
        UPDATE event_reminder r
        SET status = 'AVAILABLE', available_at = SYSTIMESTAMP
        WHERE r.status = 'PENDING' AND r.read_at IS NULL
          AND r.due_at <= SYSTIMESTAMP
          AND EXISTS (
              SELECT 1 FROM calendar_event e
              WHERE e.event_id = r.event_id AND e.ends_at > SYSTIMESTAMP
          )
    """)
    available = cursor.rowcount
    return available, expired


async def watch_reminders():
    while True:
        try:
            await asyncio.to_thread(advance_reminders)
        except oracledb.Error:
            logger.exception("Reminder check failed. Retrying on the next cycle.")
        await asyncio.sleep(POLL_SECONDS)


async def stop_reminder_task(task):
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task

