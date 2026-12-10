# code.py

The pretty-printer every emitter writes Python source with. Code is built as a small tree of `Doc`s and rendered once, so each piece decides for itself whether it fits on one line. The line width is `WIDTH` (100) and an indent level is `STEP` (4) spaces.

## Doc

Every node has:

| Member | Does |
|---|---|
| `flat()` | The node on one line. |
| `lead()` | How many characters the node must have on the current line even when it breaks: the whole flat text for an atom, the opening `(` for a call, `1` for a broken chain. |
| `render(indent, start, tail=0)` | The node starting at column `start`, with continuation lines indented to `indent`. `tail` is how many characters must still fit after it on its last line (a closing bracket, a comma, a following `.alias(`). A node that fits in `start + len(flat) + tail <= WIDTH` (`fits`) renders flat. |
| `item(indent, tail=0)` | The node as an item on its own line inside brackets. |

## Nodes

| Node | Is | When it breaks |
|---|---|---|
| `Text(text)` | Plain source. | Never. |
| `Join(parts)` | Parts written one after another (`F.col("a")` + `.alias("b")`). Each part's `tail` is worked out from the leads of the parts after it, so an earlier bracket breaks instead of a trailing short call being pushed off the line. | Its parts break. |
| `Group(head, items, tail)` | A bracketed, comma-separated list: a call `F.sum(…)`, a list `[…]` or a dict `{…}`. | One item per line, each followed by a comma, and the closing bracket back at `indent`. |
| `Infix(parts, symbols)` | `a + b - c`. Operators at the same precedence level are flattened into one `Infix`. | Black-style: one operand per line, each later line starting with its operator. |
| `Parens(inner, open="(", close=")")` | A bracketed expression (`(a + b)`, or `[...]` for an index). | The inner expression on its own indented line. |
| `Comprehension(head, body, clauses, tail)` | `{name: … for name in […]}`. | The body and each clause on their own lines. |
| `Chain(base, ops, loose=False)` | A method chain `frame.filter(…).select(…)`. A chain with more than one call always breaks into one call per line inside parentheses. A `loose` chain (`F.when(…).when(…).otherwise(…)`) stays on one line when it fits. As an item inside brackets it breaks without extra parentheses. `then(*ops)` adds calls. | `(` + base + one `.call()` per line + `)`. |

## Builders

| Function | Returns |
|---|---|
| `doc(part)` | A `Doc` from a `Doc` or a string (`Part = Doc | str`). |
| `join(*parts)` | A `Join`. |
| `call(name, *arguments, **named)` | `name(a, b, key=value)` as a `Group`. |
| `method(name, *arguments, **named)` | `.name(…)`. |
| `items(values)` | `[a, b, c]`. |
| `mapping(pairs)` | `{k: v, …}`. |
| `comprehension(head, body, *clauses, tail=)` | A `Comprehension`. |
| `chain(base, *ops)` | A `Chain`. |
| `string(value)` | A Python string literal. Double quotes are preferred, and a value with backslashes and no quotes becomes a raw string (`r"\d+"`). |
| `py(value)` | Any value as a Python literal: strings through `string`, lists, tuples and dicts item by item, everything else through `repr`. |
| `identifier(text, taken, fallback)` | A snake_case Python name from free text: `"Revenue + month"` gives `revenue_month`, and `"OrderID"` gives `order_id`. If the result is empty it uses `fallback`. If it starts with a digit or is a keyword, it is prefixed with `fallback_`. A name already in `taken` gets `_2`, `_3`, … The chosen name is added to `taken`. |

## Statement and Code

`Statement(target, value, cache=False)` is one top-level statement. `render()` writes `target = value`, or just `value` when there is no target. With `cache` set, a `.cache()` call is added to the end of the chain. An `Infix` value too long for one line is wrapped in parentheses, so its broken lines are valid Python.

`Code` is the list of statements for one cell:

| Member | Does |
|---|---|
| `assign(target, value)` | Adds `target = value` and returns the `Statement`, so `notebook.py` can turn caching on later. |
| `line(value)` | Adds a statement with no target. |
| `text()` | The statements rendered and joined with `\n`. |
