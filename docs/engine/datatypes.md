# Data types (`engine/datatypes.py`)

`TYPES` maps the names offered in Select, Formula, Formula Across Rows and the column menu's **Change type** to Polars types:

| Group | Names |
|---|---|
| Text | `String`, `Categorical` |
| Whole numbers | `Int64`, `Int32`, `Int16`, `Int8`, `UInt64`, `UInt32`, `UInt16`, `UInt8` |
| Decimals | `Float64`, `Float32`, `Decimal` (38 digits, 9 after the point) |
| Other | `Boolean`, `Date`, `Datetime` (microseconds), `Time`, `Duration` (microseconds) |

`COMMON_TYPES` are the nine types most people want, listed first: `Float64`, `Decimal`, `Int64`, `Datetime`, `Date`, `Time`, `Duration`, `String`, `Boolean`. `MORE_TYPES` is every other name in `TYPES`, in the order above.

`TYPE_CHOICES` is `""` (meaning "leave as is"), then `COMMON_TYPES`, then `MORE_TYPES`.

`TYPE_LABELS` maps each choice to a friendly name in the style of Power Query: `""` is **Keep as is**, `Float64` is **Decimal number**, `Decimal` is **Fixed decimal number**, `Int64` is **Whole number**, `Datetime` is **Date/Time**, `Date` is **Date**, `Time` is **Time**, `Duration` is **Duration**, `String` is **Text**, `Boolean` is **True/False**, and the other names get a descriptive label such as **Whole number (32-bit)** or **Positive whole number (8-bit)**. The stored value is always the technical name; labels are only shown. The tools' `type` settings pass `TYPE_LABELS` as their `labels`.

## `is_nested(dtype)` and `restore(text, dtype)`

`is_nested(dtype)` is true for record (struct), list, array, binary and object types, which have no text form. Replace Values and Split Column refuse them with `nested_field`.

`restore(text, dtype)` converts an expression holding text back to the type `dtype`, with the same rules as `cast` (`strict=False`, so values that don't convert become null). Dates, datetimes (cast on to the original unit and time zone), times and booleans are parsed as in `cast`; every other type uses a plain cast. Replace Values in Whole value mode uses it to give a non-text field its original type back.

## `cast(expr, name, source)`

Converts an expression to the named type. `source` is the expression's current type, which the caller reads from the frame's schema.

- Conversions never fail the run: values that can't convert become null (`strict=False`).
- **From text to Date, Datetime or Time**, it parses with `str.to_date` / `to_datetime` / `to_time` and infers the format. Polars 2 removed casting text straight to temporal types.
- **From text to Boolean**, it accepts `true/yes/1` and `false/no/0` (any case, surrounding spaces ignored). Anything else becomes null.
- An unknown name raises `unknown_type`.
