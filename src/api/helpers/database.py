"""Transactional import shared with Java through a PostgreSQL function."""

import os


def import_document(document, database_url=None):
    import psycopg
    from psycopg.types.json import Jsonb

    from src.api.helpers.results import redact

    connection_string = database_url or os.environ["DATABASE_URL"]
    with psycopg.connect(connection_string, connect_timeout=3) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT audit.import_document(%s)", (Jsonb(redact(document)),))
            return cursor.fetchone()[0]


def persist_session(state):
    """Save JSON first; a DB failure remains visible and can be recovered by import."""
    from src.api.helpers.results import build_document, write_results

    if not os.getenv("DATABASE_URL"):
        state["run"]["persistence"] = {"backend": "json", "status": "SAVED"}
        write_results(state)
        return True
    state["run"]["persistence"] = {"backend": "postgresql", "status": "SAVED"}
    write_results(state)
    try:
        import_document(build_document(state))
    except Exception as error:
        state["run"].update(status="ERROR", exit_code=3)
        state["run"]["persistence"] = {
            "backend": "postgresql", "status": "ERROR", "error_type": type(error).__name__,
        }
        write_results(state)
        return False
    return True
