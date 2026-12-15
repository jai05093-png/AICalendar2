# 파일 역할 — Python이 Oracle 연결을 열 때 공통으로 쓰는 부분이다. 알림 작업이나 직접 확인 코드에서 재사용한다.
import os

import oracledb


def connect():
    """IntelliJ 실행 구성의 환경 변수로 Oracle에 접속한다."""
    return oracledb.connect(
        user=os.environ["ORACLE_DB_USER"],
        password=os.environ["ORACLE_DB_PASSWORD"],
        dsn=os.environ["ORACLE_DB_DSN"],
    )