# docs/tools/join_keys.md
from collections.abc import Iterable

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.tool import require_columns

LEFT_KEY = "__left_key_"
RIGHT_KEY = "__right_key_"
FALLBACK_PREFIX = "Right_"
JOINED_UNIT = "us"


def is_text(dtype: pl.DataType) -> bool:
    return dtype == pl.String or dtype == pl.Categorical or isinstance(dtype, pl.Enum)


def target_type(left: pl.DataType, right: pl.DataType) -> pl.DataType:
    if is_text(left) and is_text(right):
        return pl.String
    if left == right:
        return left
    if left.is_integer() and right.is_integer():
        return pl.Int64()
    if left.is_numeric() and right.is_numeric():
        return pl.Float64()
    if left in (pl.Date, pl.Datetime) or isinstance(left, pl.Datetime):
        if right in (pl.Date, pl.Datetime) or isinstance(right, pl.Datetime):
            return pl.Datetime(JOINED_UNIT)
    return pl.String()


def key_expression(name: str, dtype: pl.DataType, target: pl.DataType, ignore_case: bool, trim: bool) -> pl.Expr:
    expression = pl.col(name)
    if dtype != target:
        expression = expression.cast(target)
    if target == pl.String:
        if trim:
            expression = expression.str.strip_chars()
        if ignore_case:
            expression = expression.str.to_lowercase()
    return expression


def read_pairs(rows: Iterable[dict[str, object]], first: str, second: str, label: str) -> list[tuple[str, str]]:
    pairs = [
        (str(row.get(first, "")).strip(), str(row.get(second, "")).strip())
        for row in rows
        if str(row.get(first, "")).strip() and str(row.get(second, "")).strip()
    ]
    if not pairs:
        raise EngineError("missing_setting", setting=label)
    return pairs


def key_columns(
    left: pl.LazyFrame,
    right: pl.LazyFrame,
    pairs: list[tuple[str, str]],
    ignore_case: bool,
    trim: bool,
) -> tuple[list[pl.Expr], list[pl.Expr], list[str], list[str]]:
    require_columns(left, [first for first, _ in pairs])
    require_columns(right, [second for _, second in pairs])
    left_schema = left.collect_schema()
    right_schema = right.collect_schema()
    left_exprs: list[pl.Expr] = []
    right_exprs: list[pl.Expr] = []
    left_names: list[str] = []
    right_names: list[str] = []
    for index, (first, second) in enumerate(pairs):
        target = target_type(left_schema[first], right_schema[second])
        left_names.append(LEFT_KEY + str(index))
        right_names.append(RIGHT_KEY + str(index))
        left_exprs.append(key_expression(first, left_schema[first], target, ignore_case, trim).alias(left_names[-1]))
        right_exprs.append(key_expression(second, right_schema[second], target, ignore_case, trim).alias(right_names[-1]))
    return left_exprs, right_exprs, left_names, right_names


def chosen(config_value: object, available: list[str]) -> list[str]:
    picked = [str(name) for name in config_value] if isinstance(config_value, list) else []
    if not picked:
        return available
    present = set(available)
    for name in picked:
        if name not in present:
            raise EngineError("missing_column", column=name)
    return [name for name in available if name in picked]


def clash_renames(taken: set[str], names: list[str], prefix: str, suffix: str) -> dict[str, str]:
    if not prefix and not suffix:
        prefix = FALLBACK_PREFIX
    used = taken | set(names)
    renames: dict[str, str] = {}
    for name in names:
        if name not in taken:
            continue
        new = prefix + name + suffix
        while new in used:
            new = prefix + new + suffix
        used.add(new)
        renames[name] = new
    return renames
