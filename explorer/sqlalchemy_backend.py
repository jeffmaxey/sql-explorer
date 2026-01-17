import json
from time import time
from urllib.parse import quote_plus

from django.db import DatabaseError, connections
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from explorer.ee.db_connections.models import DatabaseConnection


DEFAULT_MSSQL_DRIVER = "ODBC Driver 18 for SQL Server"
MSSQL_ENGINE = "mssql"


def _parse_extras(db_connection):
    if not db_connection.extras:
        return {}
    return json.loads(db_connection.extras) if isinstance(db_connection.extras, str) else db_connection.extras


def _query_options(extras):
    query = extras.get("query")
    return query if isinstance(query, dict) else {}


def _sqlite_url(database_name):
    if not database_name or database_name == ":memory:":
        return "sqlite:///:memory:"
    return f"sqlite:///{database_name}"


def _mssql_url(db_connection, extras):
    if extras.get("odbc_connect"):
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(extras['odbc_connect'])}"

    query = _query_options(extras)
    query.setdefault("driver", extras.get("driver", DEFAULT_MSSQL_DRIVER))
    port = int(db_connection.port) if db_connection.port and str(db_connection.port).isdigit() else None
    return URL.create(
        "mssql+pyodbc",
        username=db_connection.user or None,
        password=db_connection.password or None,
        host=db_connection.host or None,
        port=port,
        database=db_connection.name or None,
        query=query,
    )


def _mssql_url_from_settings(settings_dict, extras):
    if extras.get("odbc_connect"):
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(extras['odbc_connect'])}"

    options = settings_dict.get("OPTIONS", {}) or {}
    query = _query_options(extras)
    query.setdefault("driver", extras.get("driver", options.get("driver", DEFAULT_MSSQL_DRIVER)))
    port = settings_dict.get("PORT")
    port = int(port) if port and str(port).isdigit() else None
    return URL.create(
        "mssql+pyodbc",
        username=settings_dict.get("USER") or None,
        password=settings_dict.get("PASSWORD") or None,
        host=settings_dict.get("HOST") or None,
        port=port,
        database=settings_dict.get("NAME") or None,
        query=query,
    )


def get_sqlalchemy_url(db_connection):
    extras = _parse_extras(db_connection)
    if extras.get("sqlalchemy_url"):
        return extras["sqlalchemy_url"]

    if db_connection.is_upload:
        db_connection.download_sqlite_if_needed()

    if db_connection.is_django_alias:
        django_connection = connections[db_connection.alias]
        engine = django_connection.settings_dict.get("ENGINE")
        if engine == DatabaseConnection.SQLITE:
            return _sqlite_url(django_connection.settings_dict.get("NAME"))
        if engine == MSSQL_ENGINE:
            return _mssql_url_from_settings(django_connection.settings_dict, extras)
        raise DatabaseError(f"SQLAlchemy backend does not support Django engine '{engine}'.")

    if db_connection.engine == DatabaseConnection.SQLITE:
        name = db_connection.local_name if db_connection.is_upload else db_connection.name
        return _sqlite_url(name)

    if db_connection.engine == MSSQL_ENGINE:
        return _mssql_url(db_connection, extras)

    raise DatabaseError(f"SQLAlchemy backend does not support explorer engine '{db_connection.engine}'.")


def create_sqlalchemy_engine(db_connection):
    extras = _parse_extras(db_connection)
    engine_options = {"future": True}
    extra_options = extras.get("sqlalchemy_engine_options", {})
    if isinstance(extra_options, dict):
        engine_options.update(extra_options)
    return create_engine(get_sqlalchemy_url(db_connection), **engine_options)


def execute_sqlalchemy_query(sql, db_connection):
    engine = create_sqlalchemy_engine(db_connection)
    start_time = time()
    try:
        with engine.connect() as connection:
            result = connection.execute(text(sql))
            headers = list(result.keys())
            rows = result.fetchall()
    except SQLAlchemyError as exc:
        raise DatabaseError(str(exc)) from exc
    finally:
        engine.dispose()
    duration = (time() - start_time) * 1000
    return headers, rows, duration
