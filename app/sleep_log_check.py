# 파일 역할 — 개발 중 Oracle에 저장된 수면 기록을 직접 점검하기 위한 실행 파일이다.
from app.database import connect

TEST_EMAIL = "planner-demo01@example.invalid"
SLEPT_AT = "2026-12-10 23:30 +09:00"
WOKE_AT = "2026-12-11 07:00 +09:00"


def main():
    with connect() as connection, connection.cursor() as cursor:
        # 테스트 회원의 이메일로 실제 회원 번호를 찾는다.
        cursor.execute(
            "SELECT user_id FROM app_user WHERE email = :email",
            email=TEST_EMAIL,
        )
        member = cursor.fetchone()
        if member is None:
            raise RuntimeError(f"테스트 회원을 찾을 수 없습니다. {TEST_EMAIL}")

        user_id = member[0]
        sleep_log_id = cursor.var(int)

        cursor.execute(
            """
            INSERT INTO sleep_log (user_id, slept_at, woke_at)
            VALUES (
                       :user_id,
                       TO_TIMESTAMP_TZ(:slept_at, 'YYYY-MM-DD HH24:MI TZH:TZM'),
                       TO_TIMESTAMP_TZ(:woke_at, 'YYYY-MM-DD HH24:MI TZH:TZM')
                   )
                RETURNING sleep_log_id INTO :sleep_log_id
            """,
            user_id=user_id,
            slept_at=SLEPT_AT,
            woke_at=WOKE_AT,
            sleep_log_id=sleep_log_id,
        )
        record_id = sleep_log_id.getvalue()[0]
        connection.commit()
        print(f"수면 기록 저장 완료 | 기록 번호 {record_id} | 회원 번호 {user_id}")


if __name__ == "__main__":
    main()