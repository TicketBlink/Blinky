from sqlalchemy import text

from app.db.session import build_engine


def test_sqlite_engine_enables_foreign_keys_and_busy_timeout(tmp_path) -> None:
    database_path = tmp_path / "blinky.sqlite3"
    test_engine = build_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        with test_engine.connect() as connection:
            assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
            assert connection.execute(text("PRAGMA busy_timeout")).scalar_one() == 30000
    finally:
        test_engine.dispose()
