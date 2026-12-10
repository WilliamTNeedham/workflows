# docs/spark/types.md
import re

import polars as pl

PLAIN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SIMPLE: dict[type[pl.DataType], str] = {
    pl.String: "string",
    pl.Categorical: "string",
    pl.Enum: "string",
    pl.Boolean: "boolean",
    pl.Int8: "tinyint",
    pl.Int16: "smallint",
    pl.Int32: "int",
    pl.Int64: "bigint",
    pl.Int128: "decimal(38,0)",
    pl.UInt8: "smallint",
    pl.UInt16: "int",
    pl.UInt32: "bigint",
    pl.UInt64: "decimal(20,0)",
    pl.Float32: "float",
    pl.Float64: "double",
    pl.Date: "date",
    pl.Datetime: "timestamp",
    pl.Time: "string",
    pl.Duration: "interval day to second",
    pl.Binary: "binary",
    pl.Null: "string",
    pl.Object: "string",
}
INTEGERS: frozenset[str] = frozenset({"tinyint", "smallint", "int", "bigint"})
FLOATS: frozenset[str] = frozenset({"float", "double"})


def quoted(name: str) -> str:
    return name if PLAIN_NAME.fullmatch(name) else "`" + name.replace("`", "``") + "`"


def spark_type(dtype: pl.DataType) -> str:
    if isinstance(dtype, pl.Decimal):
        return "decimal(" + str(dtype.precision or 38) + "," + str(dtype.scale) + ")"
    if isinstance(dtype, (pl.List, pl.Array)):
        return "array<" + spark_type(dtype.inner) + ">"
    if isinstance(dtype, pl.Struct):
        return "struct<" + ",".join(quoted(f.name) + ":" + spark_type(f.dtype) for f in dtype.fields) + ">"
    return SIMPLE.get(dtype.base_type(), "string")


def ddl(schema: pl.Schema) -> str:
    return ", ".join(quoted(name) + " " + spark_type(dtype) for name, dtype in schema.items())


def is_text(dtype: pl.DataType) -> bool:
    return spark_type(dtype) == "string" and dtype != pl.Time


def is_integer(dtype: pl.DataType) -> bool:
    return dtype.is_integer()


def is_number(dtype: pl.DataType) -> bool:
    return dtype.is_numeric()


def is_date(dtype: pl.DataType) -> bool:
    return dtype == pl.Date


def is_datetime(dtype: pl.DataType) -> bool:
    return isinstance(dtype, pl.Datetime)


def is_nested(dtype: pl.DataType) -> bool:
    return isinstance(dtype, (pl.List, pl.Array, pl.Struct))
