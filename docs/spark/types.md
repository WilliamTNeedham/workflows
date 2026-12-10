# types.py

Polars types as Spark SQL types.

| Function | Returns |
|---|---|
| `spark_type(dtype)` | The Spark SQL type name. Lists and arrays become `array<…>`, structs `struct<name:type,…>` and decimals `decimal(p,s)`. The rest comes from `SIMPLE`. Anything unknown is `string`. |
| `ddl(schema)` | A DDL schema string (`order_id bigint, name string, tags array<string>`), as used by `spark.read.csv(schema=…)`, `from_json`, `from_csv` and `spark.createDataFrame(schema=…)`. |
| `quoted(name)` | A field name for DDL: plain identifiers as they are, others in backticks with inner backticks doubled. |
| `is_text`, `is_integer`, `is_number`, `is_date`, `is_datetime`, `is_nested` | Type tests the emitters and formula translations branch on. `is_text` is false for `Time`, which is also `string` in Spark. |

## SIMPLE

| Polars | Spark |
|---|---|
| String, Categorical, Enum, Null, Object | `string` |
| Boolean | `boolean` |
| Int8, Int16, Int32, Int64 | `tinyint`, `smallint`, `int`, `bigint` |
| Int128 | `decimal(38,0)` |
| UInt8, UInt16, UInt32 | `smallint`, `int`, `bigint` (the next wider signed type) |
| UInt64 | `decimal(20,0)` |
| Float32, Float64 | `float`, `double` |
| Date | `date` |
| Datetime | `timestamp` |
| Time | `string` (`HH:mm:ss` text) |
| Duration | `interval day to second` |
| Binary | `binary` |
