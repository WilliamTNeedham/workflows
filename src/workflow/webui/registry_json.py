# docs/webui/registry_json.md
from functools import cache
from pathlib import Path

from workflow.engine.datatypes import COMMON_TYPES, MORE_TYPES, TYPE_CHOICES, TYPE_LABELS
from workflow.engine.settings import Condition, Setting
from workflow.engine.tool import Port, Tool
from workflow.engine.datatypes import TYPES
from workflow.formula.functions import FUNCTIONS, MANY
from workflow.tools import CATEGORIES, TOOLS
from workflow.tools.conditions import JOINS, OPERATORS, Family, Operator, blank_condition, default_operator
from workflow.webui.frames import TYPE_KINDS, type_kind
from workflow.webui.protocol import Payload

ASSETS: Path = Path(__file__).resolve().parent.parent / "assets"
UNSET_MINIMUM = Setting("", "", None).minimum


@cache
def icon_text(name: str) -> str:
    return (ASSETS / "icons" / name).read_text(encoding="utf-8")


def port_json(port: Port) -> Payload:
    return {"name": port.name, "label": port.label, "multiple": port.multiple, "optional": port.optional, "mark": port.mark}


def condition_json(condition: Condition | None) -> list[object] | None:
    if condition is None:
        return None
    key, expected = condition
    return [key, list(expected) if isinstance(expected, tuple) else expected]


def setting_json(setting: Setting) -> Payload:
    return {
        "key": setting.key,
        "label": setting.label,
        "kind": setting.kind.value,
        "default": setting.default,
        "initial": setting.initial(),
        "choices": list(setting.choices),
        "labels": {choice: setting.choice_label(choice) for choice in setting.choices} if setting.labels else None,
        "port": setting.port,
        "columns": [setting_json(column) for column in setting.columns],
        "file_filter": setting.file_filter,
        "minimum": None if setting.minimum == UNSET_MINIMUM else setting.minimum,
        "visible_when": condition_json(setting.visible_when),
        "also_when": condition_json(setting.also_when),
        "suggest": setting.suggest,
        "secret": setting.secret,
        "extra_fields": list(setting.extra_fields),
        "row_references": setting.row_references,
    }


def tool_json(tool: type[Tool]) -> Payload:
    return {
        "key": tool.key,
        "label": tool.label,
        "category": tool.category,
        "summary": tool.summary,
        "icon": tool.icon,
        "svg": icon_text(tool.icon),
        "inputs": [port_json(port) for port in tool.inputs],
        "outputs": [port_json(port) for port in tool.outputs],
        "sink_port": tool.sink_port,
        "dynamic": tool.dynamic,
        "settings": [setting_json(setting) for setting in tool.settings],
    }


def function_json() -> list[Payload]:
    ordered = sorted(FUNCTIONS.values(), key=lambda function: function.name)
    return [
        {
            "name": function.name,
            "category": function.category,
            "minimum": function.minimum,
            "maximum": None if function.maximum >= MANY else function.maximum,
        }
        for function in ordered
    ]


def operator_json(operator: Operator) -> Payload:
    return {
        "key": operator.key,
        "label": operator.label,
        "date_label": operator.date_label,
        "families": [family.value for family in Family if family in operator.families],
        "arity": operator.arity.value,
        "value_family": operator.value_family.value if operator.value_family is not None else None,
        "negative": operator.negative,
    }


def conditions_json() -> Payload:
    return {
        "joins": list(JOINS),
        "operators": [operator_json(operator) for operator in OPERATORS],
        "defaults": {family.value: default_operator(family) for family in Family},
        "blank": blank_condition(),
    }


@cache
def registry_json() -> Payload:
    return {
        "categories": list(CATEGORIES),
        "tools": [tool_json(tool) for tool in TOOLS],
        "types": {
            "common": list(COMMON_TYPES),
            "more": list(MORE_TYPES),
            "choices": list(TYPE_CHOICES),
            "labels": dict(TYPE_LABELS),
            "kinds": {name: type_kind(dtype) for name, dtype in TYPES.items()},
        },
        "conditions": conditions_json(),
        "type_icons": {kind: icon_text("type_" + kind + ".svg") for kind in TYPE_KINDS},
        "functions": function_json(),
    }
