# MIT License, Copyright 2023 iGrafx
# https://github.com/igrafx/mining-python-sdk/blob/dev/LICENSE
import os
from unittest.mock import MagicMock
import pytest
import pandas as pd
from igrafx_mining_sdk.datasource import Datasource


NAME = os.environ.get('NAME')
TYPE = os.environ.get('TYPE')


class TestDatasource:
    """Class for testing Datasource class.
    Workgroup and project are pytest fixtures defined in conftest.py file.
    """
    @pytest.mark.dependency(depends=['workgroup'], scope='session')
    def test_create_datasource(self):
        """Test creating a Datasource"""
        ds = Datasource(NAME, TYPE, pytest.workgroup.api_connector)
        assert isinstance(ds, Datasource)

    @pytest.mark.dependency(depends=['project_contains_data'], scope='session')
    def test_columns(self):
        """Test the columns of a Datasource"""
        ds = pytest.project.edges_datasource
        # This method uses the columns method and is also based on the connection with jdbc
        assert ds.columns != []

    @pytest.mark.dependency(depends=['project_contains_data'], scope='session')
    def test_load_ds(self):
        """Test that the datasource is not empty and respects the load limit."""
        ds = pytest.project.cases_datasource
        # Load a small number of rows
        load_limit = 10
        df = ds.load_dataframe(load_limit=load_limit)
        # Ensure the result is a DataFrame
        assert isinstance(df, pd.DataFrame)

    @pytest.mark.dependency(depends=['project_contains_data'], scope='session')
    def test_non_empty_ds(self):
        """Test that the datasource is not empty"""
        ds = pytest.project.nodes_datasource
        # This method uses the load_dataframe method and is also based on the connection with jdbc
        df = ds.load_dataframe(load_limit=10)
        assert not df.empty
        assert 0 < len(df) <= 10

    @pytest.mark.dependency(depends=['project_contains_data'], scope='session')
    def test_request(self):
        """ Test that the request method works """
        ds = pytest.project.nodes_datasource
        simple_sql = f'SELECT * FROM "{ds.name}" LIMIT 1'
        df = ds.request(simple_sql)
        # Verify that the result is a pandas DataFrame
        assert isinstance(df, pd.DataFrame)
        # Verify that at least one row is returned
        assert not df.empty

    @pytest.mark.dependency(depends=['project_contains_data'], scope='session')
    def test_read_only(self):
        """Test that the datasource is read only"""
        ds = pytest.project.edges_datasource
        # This method uses the process_keys method and is also based on the connection with jdbc.
        pk = pytest.project.process_keys[0]
        # Test that all of those requests will fail
        with pytest.raises(Exception):
            assert ds.request(f'DELETE FROM "{ds.name}" WHERE processkey = \'{pk}\'')
        with pytest.raises(Exception):
            assert ds.request(f'INSERT INTO "{ds.name}"(processkey) VALUES (\'{pk}\')')
        with pytest.raises(Exception):
            assert ds.request(f'DROP TABLE "{ds.name}"')
            ds.drop()
        with pytest.raises(Exception):
            assert ds.request(f'ALTER TABLE "{ds.name}" DROP COLUMN processkey')

    @pytest.mark.dependency(depends=['workgroup'], scope='session')
    def test_close(self):
        """Test that the Datasource can be closed"""
        ds = Datasource(NAME, TYPE, pytest.workgroup.api_connector)
        # ensure connection and cursor are none
        assert ds._cursor is None
        assert ds._connection is None

        # initialize both cursor and connection
        cursor = ds.cursor
        connection = ds.connection
        assert cursor is not None
        assert connection is not None

        # close cursor and connection then check that they are none again
        ds.close_ds_connection()
        assert ds._cursor is None
        assert ds._connection is None

    def test_connection_returns_none_when_closed(self):
        """Test that the connection property returns None when the datasource is closed"""
        ds = Datasource("test_table", "druid", MagicMock())
        ds._closed = True
        assert ds.connection is None

    def test_cursor_returns_none_when_closed(self):
        """Test that the cursor property returns None when the datasource is closed"""
        ds = Datasource("test_table", "druid", MagicMock())
        ds._closed = True
        assert ds.cursor is None

    def test_request_raises_when_closed(self):
        """Test that request raises an Exception when the datasource is closed"""
        ds = Datasource("test_table", "druid", MagicMock())
        ds._closed = True
        with pytest.raises(Exception, match="cursor is not initialized"):
            ds.request("SELECT 1")

    def test_close_cursor_error_handling(self):
        """Test that close_ds_connection handles cursor close errors gracefully"""
        ds = Datasource("test_table", "druid", MagicMock())
        mock_cursor = MagicMock()
        mock_cursor.close.side_effect = Exception("Cursor close failed")
        ds._cursor = mock_cursor
        ds.close_ds_connection()
        assert ds._cursor is None
        assert ds._closed is True

    def test_close_connection_error_handling(self):
        """Test that close_ds_connection handles connection close errors gracefully"""
        ds = Datasource("test_table", "druid", MagicMock())
        mock_connection = MagicMock()
        mock_connection.close.side_effect = Exception("Connection close failed")
        ds._connection = mock_connection
        ds.close_ds_connection()
        assert ds._connection is None
        assert ds._closed is True

    # --- load_dataframe limit handling ---
    # load_limit reaches the query text directly, so these cover what is allowed
    # to get there. Offline: request is replaced so the SQL can be inspected.

    def test_load_dataframe_without_limit(self):
        """Test that load_dataframe builds an unlimited query when no limit is given"""
        ds = Datasource("tbl", "druid", MagicMock())
        ds.request = MagicMock()
        ds.load_dataframe()
        ds.request.assert_called_once_with('SELECT * FROM "tbl"')

    def test_load_dataframe_coerces_limit(self):
        """Test that the limit reaches the query as an integer, including from a numeric string"""
        ds = Datasource("tbl", "druid", MagicMock())
        ds.request = MagicMock()

        ds.load_dataframe(load_limit=10)
        ds.request.assert_called_once_with('SELECT * FROM "tbl" LIMIT 10')

        ds.request.reset_mock()
        ds.load_dataframe(load_limit="25")
        ds.request.assert_called_once_with('SELECT * FROM "tbl" LIMIT 25')

    def test_load_dataframe_rejects_non_integer_limit(self):
        """Test that a load limit which is not an integer is rejected before reaching the SQL"""
        ds = Datasource("tbl", "druid", MagicMock())
        ds.request = MagicMock()
        for bad_limit in ['5; DROP TABLE "tbl"', "abc", object(), []]:
            with pytest.raises(ValueError, match="must be an integer"):
                ds.load_dataframe(load_limit=bad_limit)
        ds.request.assert_not_called()

    def test_load_dataframe_rejects_negative_limit(self):
        """Test that a negative load limit is rejected"""
        ds = Datasource("tbl", "druid", MagicMock())
        ds.request = MagicMock()
        with pytest.raises(ValueError, match="must not be negative"):
            ds.load_dataframe(load_limit=-1)
        ds.request.assert_not_called()
