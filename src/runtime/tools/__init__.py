# docs/tools/README.md
from runtime.engine.tool import Tool
from runtime.tools.api_input import ApiInput
from runtime.tools.append_fields import AppendFields
from runtime.tools.auto_field import AutoField
from runtime.tools.cleanse import Cleanse
from runtime.tools.cross_tab import CrossTab
from runtime.tools.date_time import DateTime
from runtime.tools.explode import Explode
from runtime.tools.fill import Fill
from runtime.tools.filter import Filter
from runtime.tools.find_replace import FindReplace
from runtime.tools.formula import Formula
from runtime.tools.input_data import InputData
from runtime.tools.join import Join
from runtime.tools.json_build import JsonBuild
from runtime.tools.json_parse import JsonParse
from runtime.tools.lookup import Lookup
from runtime.tools.multi_field_formula import MultiFieldFormula
from runtime.tools.multi_row_formula import MultiRowFormula
from runtime.tools.output_data import OutputData
from runtime.tools.record_id import RecordId
from runtime.tools.running_total import RunningTotal
from runtime.tools.sample import Sample
from runtime.tools.select import Select
from runtime.tools.sort import Sort
from runtime.tools.summarize import Summarize
from runtime.tools.text_input import TextInput
from runtime.tools.text_to_columns import TextToColumns
from runtime.tools.transpose import Transpose
from runtime.tools.transpose_table import TransposeTable
from runtime.tools.union import Union
from runtime.tools.unique import Unique
from runtime.tools.unnest import Unnest
from runtime.tools.window import Window

TOOLS: tuple[type[Tool], ...] = (
    InputData,
    ApiInput,
    TextInput,
    OutputData,
    Filter,
    Sort,
    Sample,
    Unique,
    Select,
    Formula,
    MultiFieldFormula,
    MultiRowFormula,
    RecordId,
    TextToColumns,
    Cleanse,
    FindReplace,
    Fill,
    AutoField,
    DateTime,
    Join,
    Lookup,
    Union,
    AppendFields,
    Summarize,
    RunningTotal,
    CrossTab,
    Transpose,
    TransposeTable,
    Window,
    JsonParse,
    Unnest,
    Explode,
    JsonBuild,
)

REGISTRY: dict[str, type[Tool]] = {tool.key: tool for tool in TOOLS}

CATEGORIES: tuple[str, ...] = ("Input & Output", "Rows", "Columns", "Clean Up", "Combine", "Group & Pivot", "JSON")
