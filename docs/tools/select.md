# Select Columns (`tools/select.py`, key `select`)

Chooses, renames, retypes and orders fields. Input → **Output**.

## Fields table

One row per field you want to treat individually:

| Column | Meaning |
|---|---|
| Field | An input field. A missing field raises `missing_column`. |
| Keep | Untick to drop the field. |
| Rename to | New name; empty keeps the name (or the bulk rename below). |
| Type | Convert to this type; empty keeps it. |

Listed fields come out first, in table order. **Keep fields that are not listed** (default on) then adds every other field after them, in input order.

## Rules for fields that are not listed

They apply only while **Keep fields that are not listed** is on, and only to the fields not in the table; fields you listed are never removed by a rule.

| Setting | Meaning |
|---|---|
| Fields not listed: by type | Keep every type (default), **Keep only** or **Remove** one type group: Text, Numbers, Dates and times, True/False, or Records, lists and other ([fields.py](fields.md)). |
| Fields not listed: by name | Keep every name (default), **Keep names that** or **Remove names that**. |
| Names that | Contain, Begin with, End with, or Match the pattern (a regular expression). |
| Text or pattern | The text the name is compared with. A bad pattern raises `bad_pattern`. |
| Match case | Off by default. |

## Renaming in bulk

These apply to every output field that has no **Rename to** of its own, listed or not: replace text inside the name (**In those names, replace** … **With**), **Add this before every name that has no new name** and **Add this after every name that has no new name**, and **Change the case of those names** (Unchanged, UPPER, lower, Title). The replacement is done first, then prefix and suffix, then the case.

## Order of the fields

**As listed** (default), **A to Z** or **Z to A** (by output name, ignoring case), or **Unlisted fields first**.

Two output fields with the same name raise `duplicate_field`. Settings added after a workflow was saved default to "no change", so old workflows behave as before.
