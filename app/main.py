# 파일 역할 — FastAPI 앱의 시작점이다. 요청을 받을 라우터와 서버가 켜져 있는 동안 실행할 알림 작업을 연결한다.
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.calendar_chat_routes import router as calendar_chat_router
from app.reminder_service import stop_reminder_task, watch_reminders
from app.sleep_routes import router as sleep_router


# FastAPI의 시작과 종료에 맞춰 알림 확인 작업의 수명도 함께 관리한다.
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 기존 실행 구성에 Oracle 환경 변수를 넣으면 같은 서버에서 알림도 확인한다.
    has_database_config = all(
        os.environ.get(name) for name in ("ORACLE_DB_USER", "ORACLE_DB_PASSWORD", "ORACLE_DB_DSN")
    )
    task = asyncio.create_task(watch_reminders()) if has_database_config else None
    if task is None:
        logging.getLogger("uvicorn.error").info("Reminder worker disabled: Oracle environment variables are missing.")
    try:
        yield
    finally:
        if task is not None:
            await stop_reminder_task(task)


app = FastAPI(title="AICalendar2", lifespan=lifespan)
app.include_router(sleep_router)
app.include_router(calendar_chat_router)


@app.get("/health")
def health():
    # Python API가 요청을 받아 JSON을 반환하는지 확인한다.
    return {"service": "AICalendar2", "status": "ok"}

