import os

import oracledb


def connect():
    """IntelliJ 실행 구성의 환경 변수로 Oracle에 접속한다."""
    return oracledb.connect(
        user=os.environ["ORACLE_DB_USER"],
        password=os.environ["ORACLE_DB_PASSWORD"],
        dsn=os.environ["ORACLE_DB_DSN"],
    )