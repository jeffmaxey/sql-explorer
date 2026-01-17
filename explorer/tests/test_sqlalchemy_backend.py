import os
import tempfile
from unittest import mock

from django.test import TestCase
from sqlalchemy import text

from explorer import app_settings
from explorer.ee.db_connections.models import DatabaseConnection
from explorer.models import Query
from explorer.sqlalchemy_backend import create_sqlalchemy_engine


class SQLAlchemyBackendTestCase(TestCase):
    def setUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False)
        self.temp_db.close()
        self.addCleanup(os.unlink, self.temp_db.name)
        self.connection = DatabaseConnection.objects.create(
            alias="sqlalchemy-sqlite",
            engine=DatabaseConnection.SQLITE,
            name=self.temp_db.name,
        )
        engine = create_sqlalchemy_engine(self.connection)
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE animals (name text)"))
            conn.execute(text("INSERT INTO animals (name) VALUES ('peacock')"))
        engine.dispose()

    def test_query_executes_with_sqlalchemy_backend(self):
        with mock.patch.object(app_settings, "EXPLORER_BACKEND", "sqlalchemy"):
            query = Query(
                title="Animals",
                sql="select name from animals",
                database_connection=self.connection,
            )
            result = query.execute()

        self.assertEqual(result.header_strings, ["name"])
        self.assertEqual(result.data, [["peacock"]])
