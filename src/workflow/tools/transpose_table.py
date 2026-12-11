# docs/tools/transpose_table.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns
from workflow.tools.transpose import AUTOMATIC, TEXT, unified

DEFAULT_PREFIX = "Column"


class TransposeTable(Tool):
    key = "transpose_table"
    label = "Transpose"
    category = "Group & Pivot"
    icon = "transpose_table.svg"
    summary = "Swap rows and columns: every row becomes a column."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("header", "Take the new column names from this field (optional)", Kind.COLUMN, "", port="in"),
        Setting("prefix", "Name for columns without a header", Kind.TEXT, DEFAULT_PREFIX),
        Setting("name_field", "Field listing the original field names (blank = leave out)", Kind.TEXT, "Field"),
        Setting("value_type", "Type of the new columns", Kind.CHOICE, AUTOMATIC, choices=(AUTOMATIC, TEXT)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        header = str(config["header"]).strip()
        prefix = str(config["prefix"]) or DEFAULT_PREFIX
        name_field = str(config["name_field"]).strip()
        if header:
            require_columns(frame, [header])
        table = frame.collect()
        titles = (
            table.get_column(header).cast(pl.String).fill_null("").to_list()
            if header
            else [""] * table.height
        )
        names = [title or prefix + str(index + 1) for index, title in enumerate(titles)]
        seen = {name_field} if name_field else set()
        for name in names:
            if name in seen:
                raise EngineError("duplicate_field", field=name)
            seen.add(name)
        if header:
            table = table.drop(header)
        if not table.columns:
            return {"out": pl.DataFrame().lazy()}
        dtype = unified(table.schema, table.columns, config["value_type"] == TEXT)
        flipped = table.cast(dtype).transpose(
            include_header=bool(name_field), header_name=name_field or "column", column_names=names
        )
        return {"out": flipped.lazy()}
