from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import get_settings


def test_all_migrations_upgrade_on_sqlite(tmp_path, monkeypatch) -> None:
    database_path = tmp_path / "migration-test.sqlite3"
    database_url = f"sqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()

    api_root = Path(__file__).resolve().parents[1]
    alembic_config = Config(str(api_root / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(api_root / "migrations"))
    alembic_config.set_main_option("sqlalchemy.url", database_url)

    try:
        command.upgrade(alembic_config, "head")

        test_engine = create_engine(database_url)
        try:
            inspector = inspect(test_engine)
            tables = set(inspector.get_table_names())
            assert {
                "alembic_version",
                "knowledge_documents",
                "knowledge_chunks",
                "test_scenarios",
                "simulation_runs",
                "local_ai_profiles",
                "simulation_batches",
            }.issubset(tables)

            document_columns = {
                column["name"] for column in inspector.get_columns("knowledge_documents")
            }
            assert {
                "processing_status",
                "extracted_text",
                "extracted_characters",
                "extraction_error",
            }.issubset(document_columns)

            profile_columns = {column["name"] for column in inspector.get_columns("local_ai_profiles")}
            assert {"provider", "openai_compatible_base_url"}.issubset(profile_columns)

            run_columns = {column["name"] for column in inspector.get_columns("simulation_runs")}
            assert "batch_id" in run_columns
            run_foreign_keys = inspector.get_foreign_keys("simulation_runs")
            assert any(
                foreign_key["referred_table"] == "simulation_batches"
                and foreign_key["options"].get("ondelete") == "SET NULL"
                for foreign_key in run_foreign_keys
            )

            chunk_foreign_keys = inspector.get_foreign_keys("knowledge_chunks")
            assert any(
                foreign_key["referred_table"] == "knowledge_documents"
                and foreign_key["options"].get("ondelete") == "CASCADE"
                for foreign_key in chunk_foreign_keys
            )
        finally:
            test_engine.dispose()
    finally:
        get_settings.cache_clear()
