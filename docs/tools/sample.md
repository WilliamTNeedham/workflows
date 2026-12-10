# Keep Rows (`tools/sample.py`, key `sample`)

Keeps part of the rows. Input → **Output** (the rows kept) and **Other rows** (everything else, in input order).

Every mode decides, for each row, whether it is kept. With **Within each group** ticked the decision is made inside each group: row positions, counts and ranks restart for every distinct combination of those fields, so First rows with N = 1 keeps the first row of every group.

| Mode (stored value) | Keeps |
|---|---|
| First rows (`First N`, the default) | the first N rows |
| Last rows (`Last N`) | the last N rows |
| All but the first rows (`Skip N`) | everything after the first N |
| All but the last rows (`Skip last N`) | everything before the last N |
| Range of rows (`Range`) | N rows starting at row **Start at row** (1 is the first row) |
| Every Nth row (`Every Nth`) | rows Start, Start+N, Start+2N, … (N at least 1; with N = 2 and Start 1 or 2 you get odd or even rows) |
| Alternating rows (`Alternate rows`) | N rows, then **Rows to skip between** rows skipped, repeating from Start at row (Power Query's "Keep alternate rows") |
| Rows with the largest values (`Largest N`) | the N rows with the highest value of **Rank by field**, in input order |
| Rows with the smallest values (`Smallest N`) | the N rows with the lowest value |
| Random rows (`Random N`) | N random rows, in input order |
| Random percent of rows (`Random percent`) | about N% of the rows, picked at random |

**N counts** (Rows or Percent) applies to First, Last, All but the first, All but the last, Largest, Smallest and Random rows. With Percent, N is a percentage of the rows (or of the group) and the count is rounded up, so 10% of 5 rows keeps 1. Random percent always counts percent.

Largest and Smallest ignore nulls (a null never ranks). Ties are broken by input order, unless **Keep rows that tie with the last one** is ticked, which keeps every row tied with the Nth value, so more than N rows can come out.

**Random seed** (default 1) makes the random modes repeatable: the same seed and data give the same rows.

Remove-style needs are met by the second output: to remove the first 10 rows, use All but the first rows; to remove alternate rows, connect Other rows instead of Output.
