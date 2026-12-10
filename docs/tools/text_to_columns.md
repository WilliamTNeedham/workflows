# Split Column (`tools/text_to_columns.py`, key `text_to_columns`)

Splits one field, the **Field to split**, into several columns or several rows. Input → **Output**. Numbers, dates and other flat values are split by their text form; the new fields are text (chain [Detect Types](auto_field.md) to convert them). Records and lists raise `nested_field`.

## Split (the method)

| Method | Splits | Settings |
|---|---|---|
| By delimiter (default) | at a delimiter such as `,` or `\t` (tab), `\n`, `\r` | **Delimiter**; optional **Quote character**: a delimiter between two quote characters does not split, doubled quotes inside quotes stand for one quote, and the quote characters are removed from the parts. |
| By number of characters | every N characters (the last part may be shorter) | **Number of characters** |
| By positions | where each new part starts, counted from 0 | **Positions where a new part starts**, e.g. `0, 5, 10` gives characters 0-4, 5-9 and 10 onwards; the 0 is implied. A part that starts beyond the end of a short text is null. A position that is not a whole number raises `bad_value`. |
| Lowercase to uppercase | between a lower-case and an upper-case letter (`fooBar` → `foo`, `Bar`) | |
| Uppercase to lowercase | between an upper-case and a lower-case letter (`Hello` → `H`, `ello`) | |
| Digit to non-digit | between a digit and anything else (`12ab` → `12`, `ab`) | |
| Non-digit to digit | between anything else and a digit (`ab12` → `ab`, `12`) | |

**Split at** (for delimiter, number of characters and the four transitions): **Each occurrence** (default) splits everywhere; **Left-most** splits once, at the first delimiter (or after the first N characters) into two parts; **Right-most** splits once at the last one (or before the last N characters).

## Into

- **Split to columns** (default). **Number of columns** (default 2) fixes the count; 0 means as many as the longest text needs, which reads the input once to find out. **Extra text** decides what happens when a value has more parts than columns: *Leave extra text in the last column* (the remaining parts are joined back with the delimiter, or directly for non-delimiter methods) or *Drop extra text*. Left-most and Right-most always give two columns, and By positions gives one column per position. **Names of the new fields, separated by commas** (optional); missing names default to `Field_1`, `Field_2`, … **Keep the original field** (default on) keeps the source.
- **Split to rows**: every part becomes its own row, the other fields repeat. **Skip empty parts** drops empty and null parts. A null value stays a single null row.

**Trim spaces around each part** (default on) applies to both.

A new name that is already used (and not being dropped) raises `duplicate_field`. A value with no delimiter gives the whole text in the first column and nulls after it.
