# Data panel (`web/src/components/data-panel.tsx`)

The results card of the workspace. The grid is the only thing above the status bar.

- **Port bar**: a slim UiWork `ButtonGroup` of the output ports, only when the tool has more than one (Filter's True and False). Selecting one calls `controller.pickPort`, which remembers the choice (`preferPort`).
- **Body**: the Data tab shows the [grid](data-grid.md); the Messages tab the [messages panel](messages-panel.md); the Console tab the [console panel](console-panel.md). Empty, loading and error states ("Select a tool to preview its data.", "Loading preview...", "No data to show.", or the tool's problem in red) are centred in the grid area.
- **Status bar** (footer): the Data, Messages and Console tabs (Messages carries its count, tinted by the worst level; the arrow keys move between the tabs) and, at the right, the state text: "Preview, first 500 rows, 8 columns", the exact row count for a full run, "full run" after a run, or "Loading...". A run that ends in errors brings the Messages tab forward.
- **Column interactions**: the panel owns which [column menu](../data/column-menu.md) is open (sort-and-filter menu, right-click actions menu, type menu, expand or list menu) and which header is being renamed, and sends every request to `controller.applyColumn`. Menus open only on a tool's own output frame.
- **Rows**: from [`useRows`](../data/use-rows.md): the preview's rows, or, for a full run, pages loaded as the grid scrolls.

Styles are in `web/src/data/data.css`.
