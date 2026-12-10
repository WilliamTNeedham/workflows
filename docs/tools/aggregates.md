# Aggregates (`tools/aggregates.py`)

`AGGREGATES` maps an action name to a function from a column expression to its aggregate. It is shared by [Group By](summarize.md) and [Pivot](cross_tab.md).

| Action | Polars | Note |
|---|---|---|
| Sum | `sum()` | |
| Count | `count()` | non-null values |
| Count Distinct | `n_unique()` | null counts as one value |
| Count Null | `null_count()` | |
| Min / Max | `min()` / `max()` | |
| Average / Median / Std Dev | `mean()` / `median()` / `std()` | sample standard deviation |
| First / Last | `first()` / `last()` | in input order |
| Concatenate | `cast(String).str.join(", ")` | |

`GROUP_BY` ("Group By") is the extra Group By action that marks key fields. `SUMMARY_ACTIONS` is that action followed by all the aggregates.
