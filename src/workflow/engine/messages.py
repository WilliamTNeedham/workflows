# docs/engine/messages.md
from dataclasses import dataclass, field
from enum import StrEnum


class Level(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


TEMPLATES: dict[str, str] = {
    "missing_setting": "'{setting}' must be set.",
    "out_of_range": "'{setting}' must be at least {minimum}.",
    "file_not_found": "File not found: {path}",
    "unknown_format": "Cannot tell the file format of {path}; choose one in the settings.",
    "format_needs_package": "Reading {format} files needs the '{package}' package.",
    "no_files": "No files match {path}",
    "mixed_formats": "The files at {path} are of different formats; choose a format in the settings.",
    "bad_delimiter": "The delimiter must be a single character, not '{value}'.",
    "decimal_comma_delimiter": "A comma cannot be both the delimiter and the decimal mark.",
    "unknown_encoding": "Unknown text encoding '{encoding}'.",
    "encode_failed": "The data cannot be written as {encoding}: {text}",
    "missing_sheet": "{path} has no sheet '{sheet}'.",
    "missing_table": "{path} has no table '{table}'.",
    "missing_records": "{path} has nothing at '{records}'.",
    "bad_range": "'{range}' is not a column range such as A:F.",
    "file_exists": "{path} already exists.",
    "write_failed": "Could not write {path}: {text}",
    "append_unsupported": "Adding to an existing file works for CSV and JSON Lines, not {format}.",
    "unsupported_combination": "{option} cannot be used together with {other}.",
    "token_failed": "Could not get an access token from {url}: {text}",
    "missing_column": "Field '{column}' is not in the input.",
    "bad_value": "'{value}' is not a valid {kind} for '{field}'.",
    "missing_value": "Enter a value for the '{field}' condition.",
    "unknown_operator": "Unknown condition '{operator}'.",
    "operator_not_for_type": "'{operator}' cannot be used on '{field}' ({kind}).",
    "unknown_type": "Unknown data type '{type}'.",
    "not_text_field": "'{field}' is not a text field.",
    "nested_field": "'{field}' holds records or lists, which are not text; turn it into text first (JsonEncode in a Formula).",
    "not_number_field": "'{field}' is not a number field.",
    "bad_pattern": "'{pattern}' is not a valid pattern: {text}",
    "bad_json": "'{field}' holds text that is not valid JSON: {text}",
    "not_struct_field": "'{field}' is not a record (struct) field.",
    "not_list_field": "'{field}' is not a list field.",
    "missing_key": "Record field '{field}' has no key '{key}'.",
    "not_date_field": "'{field}' is not a date, datetime or time field.",
    "duplicate_field": "Field '{field}' would appear more than once in the output.",
    "append_type_mismatch": "Field '{field}' is {first} in one input and {second} in another; choose how to handle different types in the settings.",
    "http_error": "The server answered {status} {reason} for {url}",
    "network_error": "Could not reach {url}: {text}",
    "missing_path": "The response from {url} has nothing at '{path}'.",
    "bad_fragment": "The clipboard does not hold workflow tools.",
    "input_not_connected": "Input '{port}' is not connected.",
    "unknown_tool": "Unknown tool '{tool}'.",
    "skipped": "Not run because an upstream tool failed.",
    "cycle": "Connections form a loop.",
    "invalid_connection": "Those ports cannot be connected.",
    "not_a_workflow": "{path} is not a workflow file.",
    "engine_error": "{kind}: {text}",
    "written": "Wrote {rows} rows to {path}",
    "run_complete": "Ran {nodes} tools in {seconds}s.",
    "run_complete_reused": "Ran {nodes} tools in {seconds}s; {reused} reused from the last run.",
    "formula_empty": "The expression is empty.",
    "formula_unexpected_character": "Unexpected character '{character}' at position {position}.",
    "formula_unterminated_string": "Text starting at position {position} has no closing quote.",
    "formula_unterminated_field": "Field reference at position {position} has no closing ']'.",
    "formula_bad_number": "'{text}' at position {position} is not a number.",
    "formula_unexpected": "Unexpected '{token}' at position {position}.",
    "formula_unexpected_end": "The expression ends too early.",
    "formula_unknown_name": "Unknown name '{name}' at position {position}. Fields are written [Like This].",
    "formula_unknown_field": "Field '{field}' is not in the input.",
    "formula_unknown_function": "Unknown function '{function}'.",
    "formula_argument_count": "{function} takes {minimum} to {maximum} arguments, not {given}.",
    "formula_literal_required": "Argument {argument} of {function} must be a fixed value, not a field or expression.",
    "formula_unknown_unit": "Unknown date unit '{unit}'.",
    "formula_whole_number_required": "Argument {argument} of {function} must be a whole number.",
}


@dataclass(frozen=True, slots=True)
class Message:
    level: Level
    code: str
    node: str | None = None
    detail: dict[str, object] = field(default_factory=dict)

    def render(self) -> str:
        template = TEMPLATES.get(self.code)
        if template is None:
            return self.code
        return template.format_map(self.detail)


class EngineError(Exception):
    def __init__(self, code: str, **detail: object) -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail

    def message(self, level: Level = Level.ERROR, node: str | None = None) -> Message:
        return Message(level, self.code, node, self.detail)
