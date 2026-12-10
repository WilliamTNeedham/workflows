# Row Number (`tools/record_id.py`, key `record_id`)

Adds a running number to every row. Input → **Output**.

| Setting | Default | Meaning |
|---|---|---|
| Field name | `RecordID` | The new field. A name already in the input raises `duplicate_field`. |
| Start at | 1 | The first number. |
| Step | 1 | The difference between rows; negative counts down. |
| Restart for each | none | Fields that define groups; the number restarts at **Start at** in each group. Rows keep their input order. |
| Format | Number | **Number** gives an Int64. **Text with leading zeros** gives text padded with zeros to **Digits** (default 4) after the optional **Text before the number**, e.g. `INV-0007`. |
| Position | First | Where the field goes: **First**, **Last**, or **After a field**. |
| After field | (none) | After a field only: the field the number goes after; a missing one gives `missing_column`. |

The number follows input order: row 1 is `start`, row 2 is `start + step`, and so on.
