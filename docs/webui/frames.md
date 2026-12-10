# Frames as JSON (`webui/frames.py`)

Turns Polars data into the JSON in [bridge.md](bridge.md#frames).

| Name | What it does |
|---|---|
| `TYPE_KINDS` | The icon kinds: `text`, `category`, `record`, `list`, `integer`, `fixed`, `decimal`, `date`, `datetime`, `time`, `duration`, `bool`, `other`. |
| `type_kind(dtype)` | A dtype to its kind (strings and enums are `text`, structs `record`, lists and arrays `list`, `Decimal` `fixed`, other numbers `decimal`). |
| `nested_kind(series)` | `record`, `list`, `json` or `None`. Text counts as JSON when the first 20 non-empty values among the first 1000 rows all start with `{` or `[`. |
| `cell(value)` | One value as JSON: integers beyond 2^53 - 1, `Decimal`, durations and anything unknown become text; NaN and infinities become `"NaN"`, `"Infinity"`, `"-Infinity"`; dates and times are ISO text; binary is hex; records and lists recurse. |
| `group_of(dtype)` | The Transform menu a dtype gets: `Text`, `Number`, `Date`, `Date/Time`, `Time`, `Duration`, `True/False`, `Record`, `List`, or `""`. Ported from the Qt designer's `transforms.group_of`. |
| `type_name(dtype)` | The engine type name (`TYPES` key) with the same base type, or `""`. |
| `record_keys(dtype)` | The field names of a struct dtype, else `[]`. |
| `column_json`, `schema_json` | A column (`name`, `dtype`, `kind`, `nested`, `numeric`, `family`, `type`, `group`, `text_tools`, `keys`: the facts the column menu needs, so the frontend does not guess from dtype text) and a schema column (`name`, `dtype`, `kind`, `family`). `family` is `conditions.family`. |
| `frame_json(frame, offset, limit)` | A page: `columns` for the whole frame, `rows` for the slice, `height` of the whole frame and the `offset`. Text and booleans skip conversion for speed. |
| `PAGE_LIMIT` | 1000, the most rows `result_rows` returns in one call. |

No tool output is ever sent whole except a preview, which the engine has already cut to its row limit.
