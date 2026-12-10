# Column actions (`web/src/column-actions.ts`)

An exact port of `MainWindow.apply_column_action` from the Qt designer: what a click in a data column's menu does to the workflow. A pure function, so it is testable and the controller only commits the result.

`applyColumnRequest(workflow, tools, nodeId, port, request)` returns `Applied` (`{workflow, select, port}`: the new workflow, the node to select, the output port to preview) or `null` when the request does not apply.

## Requests

`ColumnRequest` is one of: `sort`, `rename`, `type`, `remove` (with `others`), `fill` (`up`), `formula` (a Transform, Duplicate column, with `type` and `output`), `expand` (record keys and the prefix option), `explode` (list to rows), `parse_json`, `duplicates` (`keep`), `replace`, `split`, `group`, `unpivot` and `filter` (conditions).

## Merge or insert

Each request either changes the selected tool, when it already is that kind of step, or inserts a new tool after it with `insertAfter` ([workflow](workflow.md)) on the output the user was looking at.

- **Filter**: merged into a Filter in Conditions mode when the added conditions and the existing ones have no Or (`hasOr`); otherwise a new "Filtered rows" step.
- **Sort**: the field is put first in a Sort's keys (replacing its own earlier entry); else a new "Sorted rows".
- **Rename, Change type, Remove columns**: one Select step ("Renamed columns", "Changed type", "Removed columns", "Removed other columns"); an existing Select is edited in place.
- **Fill**: merged into a Fill going the same way ("Filled down", "Filled up").
- **Formula**: merged into a Formula step when the selected tool is one and writes the same output, else a new one ("Transformed columns", "Duplicated column", the copy named with `COPY_SUFFIX`).
- **Duplicates, Replace values, Split, Group by, Unpivot, Expand, Parse JSON**: always a new step, named by `STEP_NAMES`. Duplicates prefer the port the user was viewing.

`STEP_NAMES` holds every step name; there are no other literals.
