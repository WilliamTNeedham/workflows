# Column transforms (`web/src/transforms.ts`)

The Transform submenu of the column menu, ported from the Qt designer. `TRANSFORMS` maps a type group (`Text`, `Number`, `Date`, `Date/Time`, `Time`, `Duration`, `True/False`, `Record`, `List`) to the transforms offered for it. A `Transform` has a `label`, an `expression` template and `ask`: `none`, `digits` (decimal places, `DIGITS_RANGE` -15 to 15) or `separator` (default `DEFAULT_SEPARATOR`, ", ").

- The template holds `{field}` (`FIELD_MARK`) and `{arg}` (`ARG_MARK`). `transformExpression(transform, field, arg)` replaces both in one pass, so a field named `{arg}` is never substituted twice; the field is written with [Formula](formula.md).
- `argumentText(transform, entered)` turns what the dialog collected into the text for `{arg}`: a number as it is, a separator as a [Formula](formula.md).
- `LIST_TRANSFORMS` are the List group, offered by the list column menu; `PARSE_JSON` is the label of the JSON text column's step.

The groups come from the frame's `group`, computed by the host (see the bridge's Frame column fields).
