# emitters/

One emitter per tool. An emitter is `Emit = Callable[[Step], None]` ([notebook.md](notebook.md)). It writes the node's PySpark into `step.code`, asks for the imports it uses with `step.need`, and raises `EngineError` for a setting it cannot do without. It writes code for exactly this node's settings and schemas: there is no shared helper library, and a setting left at its default adds nothing.

`emitters/__init__.py` exports `EMITTERS`, every tool key mapped to its emitter, made from the modules' `IO_EMITTERS`, `ROW_EMITTERS`, `COLUMN_EMITTERS`, `CLEAN_EMITTERS`, `COMBINE_EMITTERS`, `GROUP_EMITTERS` and `JSON_EMITTERS`. It has exactly the keys of `workflow.tools.REGISTRY`, so a new tool needs an emitter here.

Code is built with [code.md](code.md) and [expr.md](expr.md), and formulas with [formula.md](formula.md).

## common.py

| Name | Does |
|---|---|
| `WINDOW`, `LAKEHOUSE`, `STEP`, `BEFORE`, `AFTER` | The `Window` import line, the Lakehouse mount `/lakehouse/default/`, one indent, and the running (`unboundedPreceding`…`currentRow`) and remaining (`currentRow`…`unboundedFollowing`) window bounds. |
| `names(values)` | A column-list setting as a list of strings. |
| `texts(fields)` | `["a", "b"]` code. |
| `fields_of(schema, chosen)` | The chosen fields, or `missing_column` for the first one the input lacks. |
| `with_columns(pairs)` | `.withColumn(name, value)` for one pair, `.withColumns({…})` for several. |
| `per_field(fields, build)` | One step applied to many fields. `build(name, value)` gives each field's expression. Fields whose expression is the same apart from the field share one `.withColumns({name: … for name in [...]})` comprehension over `F.col(name)`. Others, and names that need backticks, go into an explicit mapping. |
| `casts(schema, chosen=None)` | `(name, F.col(name).cast(type))` for every non-text field: used after reading everything as text. |
| `window(step, groups, *order)` | `Window.partitionBy(...).orderBy(...)`, or `Window.orderBy(...)` when there are no groups. |
| `frame_of(spec, bounds)` | `spec.rowsBetween(...)`. |
| `block(step, lines)`, `function(name, arguments, body)` | Write a plain Python `def` (used for pandas reads and writes, the Web API fetch and interpolation). |

## io.py

| Tool | Emits |
|---|---|
| Input (`input`) | CSV: `spark.read.csv(PATH, schema="<DDL>", header=…, …)` with the exact schema the planner found, so Spark does no inference. Only options that differ from Spark's defaults are passed. Skipped rows or a multi-character comment use `spark.read.text` with a row number per file and `F.from_csv`. Several null markers or a decimal comma read as text and convert after. Parquet: `spark.read.parquet`. JSON and JSON Lines: `spark.read.json` with a DDL schema. A records path reads the JSON in plain Python and parallelises the records. Excel and Arrow: a `read_<name>()` function through pandas (sheets, named tables, ranges, all sheets with the sheet column), then `spark.createDataFrame` with a text schema and casts. Wildcards and folders pass the path to Spark, or loop over `glob.glob` for pandas. A web address downloads with `requests`. The file-name column comes from `_metadata.file_name`. Max rows adds `.limit(n)`. |
| Text Input (`text_input`) | `spark.createDataFrame([(…), …], schema="<DDL>")` with the planned rows as Python literals (dates as `date(…)`, datetimes as `datetime(…)`). |
| Web API (`api_input`) | A `fetch_<name>()` function: a `requests.Session` with a `Retry`/`HTTPAdapter`, headers, parameters only when needed, the sign-in, the body, paging (next link, cursor, page or offset) and the records path. It returns the records, which `spark.read.json` reads with the planned DDL schema. Secret settings are written as parameters (`WEB_API_TOKEN`), not inline. |
| Output (`output`) | CSV, Parquet and JSON Lines: `write_single_file(frame, PATH, "csv", header=True, …)`, or `write_file_per_value(frame, PATH, "field", "csv", …)` when split by a field ([notebook.md](notebook.md)), with `mode="append"` or `mode="errorifexists"` when not overwriting and only the writer options that differ (separator, quoting, null text, encoding, Java date formats, compression, a zstd level). Decimals and decimal commas are applied with `format_string` and `regexp_replace` first. Excel (openpyxl tables and styles), JSON, Arrow, and CSV that Spark cannot write exactly, go through a `write_<name>(table)` pandas function called with `frame.toPandas()`. Appending is only possible for CSV and JSON Lines and raises `append_unsupported` otherwise, as the engine does. |

## rows.py

| Tool | Emits |
|---|---|
| Filter (`filter`) | `.filter(keep)`, and `.filter(~keep \| keep.isNull())` for the false output when it is used, so a null result goes to false as in the engine. Conditions are built per row with the field's type: `isin`, `between`, `startswith`, `rlike`, null and empty tests. Expression mode translates the formula. |
| Sort (`sort`) | `.orderBy(F.asc_nulls_last("a"), …)`. Ignore-case sorts on `F.lower`. Natural sorts pad digit runs with `regexp_extract_all` and `transform`. |
| Sample (`sample`) | First N with no groups: `.limit(n)`. Everything else numbers rows: `_row` by `monotonically_increasing_id`, a `_position` from `row_number` (or `rank` with ties) over the groups ordered by `_row`, the field or `F.rand(seed)`, and a group `_size` only when the mode needs it. The kept condition is worked out per mode, then the helper columns are dropped. |
| Unique (`unique`) | All fields, keep first, no duplicates output: `.dropDuplicates()`. Otherwise a `row_number` (or a count for "only unique") over `Window.partitionBy(keys)`, with keys trimmed and lowered when asked. |

`fresh(schema, wanted)` picks a helper column name the input does not already have.

## columns.py

| Tool | Emits |
|---|---|
| Formula (`formula`) | One `withColumns({...})` for consecutive rows, starting a new one only when a row uses a field an earlier row in the same batch makes. A row with a type casts its value with `type_cast`, which uses `to_date`, `to_timestamp`, a true/false `isin` for booleans and `date_format(…, "HH:mm:ss")` for times, and leaves the value alone when it already has the type. |
| Multi-Field Formula (`multi_field_formula`) | `per_field` with the expression translated for each field, so identical expressions share one comprehension. |
| Multi-Row Formula (`multi_row_formula`) | A `<name>_rows` window spec (`Window.partitionBy(groups).orderBy("_row")`, or `Window.orderBy("_row")`) and `F.lag`/`F.lead(field, n)` over it for each `[Row±n:field]`, with the "missing row" value as the default. `_row` is added only when a reference needs it. |
| Select (`select_columns`) | The narrowest form: `.drop(...)` when only fields are removed, `.withColumnRenamed` / `.withColumnsRenamed` when only renamed, otherwise one `.select("a", F.col("b").alias("c"), F.col("d").cast("bigint"), …)` in the chosen order. |
| Record ID (`record_id`) | `F.row_number().over(Window.orderBy(F.monotonically_increasing_id()))` (per group when grouped), scaled by the step and start, and `format_string("%04d")`-style padding with the prefix for text IDs. Placed first, last or after a field with a `select`. |
| Text to Columns (`text_to_columns`) | `F.split` by delimiter (a quote-aware look-ahead regex when quotes are kept together), by fixed length, by positions or by type transitions. Columns mode indexes the parts into new fields. Rows mode uses `F.explode_outer`. |

## clean.py

| Tool | Emits |
|---|---|
| Cleanse (`cleanse`) | `per_field` over the chosen fields: trims with `regexp_replace`, removes letters, digits or punctuation with regexes, collapses whitespace, case changes, and `F.translate` with an accent table built at import from the Latin ranges (written in 80-character pieces). Missing values are filled by type. |
| Find Replace (`find_replace`) | `regexp_replace` with an escaped pattern for whole, start, end and part matches (`(?i)` when case is ignored) or the user's regex. A lookup table is collected once to a dict and applied with `F.create_map(...)[F.col(x)]`. Non-text fields are cast to text and back. |
| Fill (`fill`) | A value: `F.coalesce` with a literal of the field's type. Down and up: `F.last` / `F.first(…, ignorenulls=True)` over a running or remaining window, with a row limit when one is set. Interpolate: a generated `interpolate_<name>` function over the previous and next known values. Mean, median, lowest and highest: per-group windows when grouped, else one `.agg(...).first()` collected to a dict and applied as `F.lit` values. Most common: per-field counts with a deterministic pick (highest count, then lowest value). |
| Auto Field (`auto_field`) | Casts each text field to the type the planner settled on, using `F.translate` for number text and the same day-order patterns as the engine for dates (`F.coalesce` over `to_date`/`to_timestamp` with each pattern, listed once as a module-level list). Columns the planner dropped as empty are dropped. |
| Convert Dates (`date_time`) | Text to date, datetime or time with the chosen or detected format (Java patterns from [patterns.md](patterns.md), with optional parts for times), date to text with `date_format`, Excel serial and Unix epoch numbers with `date_add` / `timestamp_micros`, and time zones with `from_utc_timestamp` / `to_utc_timestamp`. |

## combine.py

| Tool | Emits |
|---|---|
| Join (`join`) | `left.alias("l").join(right.alias("r"), F.col("l.a") == F.col("r.b") & …, how)`. Ignore-case and trim wrap the keys in `F.lower` / `F.trim`, and keys of different types are cast to a common type. Null keys match only when asked (`eqNullSafe`). The joined output selects `"l.*"` / `"r.*"` when a whole side is kept unchanged, or each field with its rename. The left and right outputs are `left_anti` joins. An indicator column is made from side markers. Merged keys are `F.coalesce`d. |
| Lookup (`lookup`) | A left join against the lookup table reduced to one row per key with `row_number` over a `<name>_first` / `<name>_last` window, bringing the chosen fields. The found flag is `F.col("r.<key>").isNotNull()`. |
| Union (`union`) | `unionByName(...)`, with `allowMissingColumns=True` when the inputs' fields differ. By position renames with `toDF(...)` where the names differ. Common fields only adds a `select`. "To text" casts only the fields whose types clash to `string`. A source label adds a literal column per input. |
| Append Fields (`append_fields`) | `target.crossJoin(source)`, with a `select` for the chosen fields and clashing names renamed, and `F.broadcast(source.limit(1))` for first row only. |

## group.py

| Tool | Emits |
|---|---|
| Summarize (`summarize`) | `.groupBy(...).agg(...)` with one aggregate per row. Simple actions map onto Spark aggregates (`sum`, `avg`, `median`, `stddev`, `var_pop`, `count_distinct`, `mode`, …). Ordered ones (first, last, concatenate, list) use `min_by`/`max_by` or `sort_array(collect_list(struct("_row", value)))`. Percentile indexes the sorted list. "Order of first appearance" adds `F.min("_row")` and orders by it. With no group fields it is `.agg(...)` alone. |
| Running Total (`running_total`) | `F.sum(...).over(<name>_rows)` per field over a running window ordered by `_row` (and by group), keeping nulls null. |
| Window (`window`) | Group totals and averages and percent of total: `F.sum/avg(...).over(<name>_groups)` per group, or with no groups one `.agg(...).first()` collected and applied as `F.lit` values. Moving aggregates: `F.avg/sum/min/max/median/stddev/count(...)` over a `<name>_rows` spec with `rowsBetween` bounds for the size and position, null until the window is full when asked. Previous, next, change and percent change: `F.lag` / `F.lead` over the ordered spec. |
| Cross Tab (`cross_tab`) | `.groupBy(groups).pivot(header, [values])` with the header values fixed from the planned output, then `.agg(...)`. Null headers become `"Null"` first. A fill value adds `.fillna(value, subset=[...])`. |
| Transpose (`transpose`) | `.unpivot(keys, data, "Name", "Value")`, casting the data fields to a common type first. |
| Transpose Table (`transpose_table`) | Unpivot, then pivot on the header with the titles fixed from the planned output, ordered back with `array_position`. |

## json.py

| Tool | Emits |
|---|---|
| Parse JSON (`json_parse`) | `F.from_json(value, "<DDL>")` with the structure inferred at export from the planned input (the engine's own inference), and `{"mode": "FAILFAST"}` when the setting is "Stop with an error". Paths use `get_json_object(value, "$.path")` cast to the chosen type. "Expand into columns" expands the parsed struct level by level into named fields. |
| Unnest (`unnest`) | A `select` with every record field written out: `F.col("rec")["field"].alias("rec.field")`, over as many levels as asked. |
| Explode (`explode`) | `F.explode_outer` (or `explode` when empty lists are dropped) for one field, `F.arrays_zip` then explode for several, and `F.posexplode_outer` when a position column is wanted. |
| Build JSON (`json_build`) | `F.to_json(F.struct(...), {"ignoreNullFields": "false"})`, dropping the source fields when asked. |
