# docs/tools/README.md
from workflow.engine.tool import Tool
from workflow.tools.api_input import ApiInput
from workflow.tools.append_fields import AppendFields
from workflow.tools.auto_field import AutoField
from workflow.tools.cleanse import Cleanse
from workflow.tools.cross_tab import CrossTab
from workflow.tools.date_time import DateTime
from workflow.tools.explode import Explode
from workflow.tools.fill import Fill
from workflow.tools.filter import Filter
from workflow.tools.find_replace import FindReplace
from workflow.tools.formula import Formula
from workflow.tools.input_data import InputData
from workflow.tools.join import Join
from workflow.tools.json_build import JsonBuild
from workflow.tools.json_parse import JsonParse
from workflow.tools.lookup import Lookup
from workflow.tools.multi_field_formula import MultiFieldFormula
from workflow.tools.multi_row_formula import MultiRowFormula
from workflow.tools.output_data import OutputData
from workflow.tools.record_id import RecordId
from workflow.tools.running_total import RunningTotal
from workflow.tools.sample import Sample
from workflow.tools.select import Select
from workflow.tools.sort import Sort
from workflow.tools.summarize import Summarize
from workflow.tools.text_input import TextInput
from workflow.tools.text_to_columns import TextToColumns
from workflow.tools.transpose import Transpose
from workflow.tools.transpose_table import TransposeTable
from workflow.tools.union import Union
from workflow.tools.unique import Unique
from workflow.tools.unnest import Unnest
from workflow.tools.window import Window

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
