# Value checklist (`web/src/editors/value-list.tsx`)

A searchable checklist of distinct values, used by the filter value menu in the data panel and by the "one of" condition popup.

- `Value` is a cell as text or `null`; `asText(cell)` converts, `displayValue` shows `(null)` or `(blank)`.
- `ValueChecklist({values, checked, onChange, truncated, loading, label})`: a search box, `(Select all)` with an indeterminate state, then one row per value . `truncated` adds the "list may be incomplete" note (`INCOMPLETE`); `loading` shows a spinner.
