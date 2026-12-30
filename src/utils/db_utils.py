from typing import Any, Mapping, Optional, Sequence


class DatabricksDBUtils:
    """Manage Spark sessions and common Databricks table operations.

    Supply an existing Spark session when running in a Databricks job, or call
    ``connect`` to use the current runtime or Databricks Connect configuration.
    Table arguments can be ``table``, ``schema.table``, or
    ``catalog.schema.table`` names.
    """

    def __init__(self, spark: Any = None, catalog: Optional[str] = None, schema: Optional[str] = None) -> None:
      """Initialize the helper with an optional Spark session and namespace.

      Args:
          spark: Existing PySpark or Databricks Connect SparkSession, if any.
          catalog: Default Unity Catalog catalog for unqualified table names.
          schema: Default schema for unqualified table names.
      """
      self.spark = spark
      self.catalog = catalog
      self.schema = schema

    def connect(self) -> Any:
      """Create or retrieve a Spark session for a Databricks connection.

      Returns:
          Any: The active SparkSession or Databricks Connect session.

      """

      if self.spark is not None:
        return self.spark

    def close(self) -> None:
      """Stop the Spark session held by this helper, if one is connected.

      Args:
          None. The session is obtained from the instance.
      """
      if self.spark is not None:
        self.spark.stop()
        self.spark = None

    def table_name(self, catalog: str, schema: str, table_name: str) -> str:
       return f'{catalog}.{schema}.{table_name}'

    @staticmethod
    def execute_sql(self, statement: str) -> Any:
      """Execute a Spark SQL statement and return its DataFrame result.

      Args:
          statement: SQL statement to run on the connected Spark session.

      Returns:
          Any: The DataFrame returned by ``SparkSession.sql``.

      Raises:
          RuntimeError: If ``connect`` has not established a session.
      """

      if self.spark is None:
        raise RuntimeError("Connect to a Spark session before running SQL.")
      
      return self.spark.sql(statement)

    def read_df(self, table: str, columns: Optional[Sequence[str]] = None, where: Optional[str] = None) -> Any:
      """Read a table into a Spark DataFrame, with optional projection/filter.

      Args:
          table: Table, schema.table, or catalog.schema.table name.
          columns: Optional column names to select.
          where: Optional Spark SQL filter expression.

      Returns:
          Any: A Spark DataFrame for the requested table data.
      """

      df = self.spark.table(self._table_name(table))
      
      if columns:
        df = df.select(*columns)
      
      if where:
        df = df.where(where)
      
      return df

    def write_df(self, df: Any, table: str, mode: str = "append", format: str = "delta", options: Optional[Mapping[str, str]] = None) -> None:
        """Write a Spark DataFrame to a table using the requested write mode.

        Args:
            df: Spark DataFrame to save.
            table: Destination table name, optionally catalog qualified.
            mode: ``append``, ``overwrite``, ``error``, or ``ignore``.
            format: Storage format; defaults to Delta Lake.
            partition_by: Optional column names used to partition the table.
            options: Optional writer options such as schema evolution settings.
            overwrite_schema: Replace the target schema during overwrite mode.
        """

        if mode not in {"append", "overwrite", "error", "ignore", "errorifexists"}:
          raise ValueError("mode must be append, overwrite, error, or ignore.")
        
        writer = df.write.format(format).mode(mode)
        
        if options:
          writer = writer.options(**dict(options))
        
        writer.saveAsTable(table)

    def insert_df(self, df: Any, table: str) -> None:
        """Append DataFrame rows to an existing table.

        Args:
            df: Spark DataFrame to append. Its columns must match the table.
            table: Destination table name, optionally catalog qualified.
        """
        self.write_df(df, table)

    def merge_df(self, df: Any, target_table: str, keys: Sequence[str], update_columns: Optional[Sequence[str]] = None, insert_columns: Optional[Sequence[str]] = None, update_condition: Optional[str] = None, delete_condition: Optional[str] = None, source_alias: str = "source", target_alias: str = "target") -> None:
        """Merge source DataFrame rows into a Delta table by key columns.

        Matching rows are updated, and non-matching rows are inserted. Optional
        delete and update conditions are SQL predicates evaluated on matches.

        Args:
            frame: Source Spark DataFrame.
            target_table: Existing Delta table name, optionally catalog qualified.
            keys: One or more column names used to match source and target rows.
            update_columns: Columns to update; defaults to all source columns.
            insert_columns: Columns to insert; defaults to all source columns.
            update_condition: Optional SQL condition restricting matched updates.
            delete_condition: Optional SQL condition deleting matched target rows.
            source_alias: Alias used for the source DataFrame in merge expressions.
            target_alias: Alias used for the target Delta table.

        Raises:
            ValueError: If no match key is provided.
            ImportError: If Delta Lake's DeltaTable API is unavailable.
        """

        source_columns = list(frame.columns)
        update_columns = list(update_columns) if update_columns is not None else source_columns
        insert_columns = list(insert_columns) if insert_columns is not None else source_columns
        missing = (set(keys) | set(update_columns) | set(insert_columns)) - set(source_columns)
        if missing:
            raise ValueError(f"Source DataFrame is missing columns: {sorted(missing)}")

        target_name = self._table_name(target_table)
        source = frame.alias(source_alias)
        target = DeltaTable.forName(self.spark, target_name).alias(target_alias)
        join_condition = " AND ".join(
            f"{self._quote_identifier(target_alias)}.{self._quote_identifier(key)} = "
            f"{self._quote_identifier(source_alias)}.{self._quote_identifier(key)}"
            for key in keys
        )
        merge = target.merge(source, join_condition)

        if delete_condition:
            merge = merge.whenMatchedDelete(condition=delete_condition)
        update_values = {
            column: f"{self._quote_identifier(source_alias)}.{self._quote_identifier(column)}"
            for column in update_columns
        }
        insert_values = {
            column: f"{self._quote_identifier(source_alias)}.{self._quote_identifier(column)}"
            for column in insert_columns
        }
        if update_values:
            merge = merge.whenMatchedUpdate(condition=update_condition, set=update_values)
        if insert_values:
            merge = merge.whenNotMatchedInsert(values=insert_values)
        merge.execute()


