# docs/formula/rows.md
import re
from collections.abc import Callable, Collection

import polars as pl

from workflow.engine.messages import EngineError
from workflow.formula.compiler import Resolve

ROW_REFERENCE = re.compile(r"^Row([+-]\d+):(.+)$", re.DOTALL)

Missing = Callable[[str], object]


def no_default(field: str) -> object:
    return None


def row_reference(name: str) -> tuple[int, str] | None:
    found = ROW_REFERENCE.match(name)
    if found is None:
        return None
    return int(found.group(1)), found.group(2)


def row_resolver(columns: Collection[str] | None, groups: list[str], missing: Missing = no_default) -> Resolve:
    known = None if columns is None else set(columns)

    def resolve(name: str) -> pl.Expr | None:
        found = row_reference(name)
        if found is None:
            return None
        offset, field = found
        if known is not None and field not in known:
            raise EngineError("formula_unknown_field", field=field)
        shifted = pl.col(field).shift(-offset, fill_value=missing(field))
        return shifted.over(groups) if groups else shifted

    return resolve
