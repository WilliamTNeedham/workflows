/// docs/web/components/header.md
import { Button } from "@uiwork/button/button";
import { Menu, menuSeparator, type MenuEntry } from "@uiwork/menu/menu";
import { Tooltip } from "@uiwork/tooltip/tooltip";
import { COMMANDS, hintOf, type CommandId } from "../commands";
import { ICONS } from "../icons";
import { isDirty, type Panel } from "../store";
import { useAppState, useController } from "../store-react";
import { Glyph } from "./glyph";
import "../chrome.css";

const IDS = Object.keys(COMMANDS) as CommandId[];

const TIPS: Readonly<Partial<Record<CommandId, string>>> = {
  undo: "Undo the last change",
  redo: "Redo the change you undid",
  run: "Run the whole workflow",
  runTo: "Run the selected tool and everything before it",
  exportFabric: "Save the workflow as a PySpark notebook for Microsoft Fabric",
};

const PANELS: ReadonlyArray<readonly [Panel, string]> = [
  ["side", "Tools"],
  ["properties", "Properties"],
  ["bottom", "Data and Messages"],
];

interface ToolButtonProps {
  id: CommandId;
  enabled: boolean;
  variant?: "primary" | "secondary";
  label?: string;
}

function ToolButton({ id, enabled, variant, label }: ToolButtonProps) {
  const controller = useController();
  const command = COMMANDS[id];
  const hint = hintOf(id);
  const text = (TIPS[id] ?? command.label) + (hint === "" ? "" : " (" + hint + ")");
  return (
    <Tooltip text={text}>
      {(describedBy) => (
        <Button
          className={label === undefined ? "tb tb-icon" : "tb"}
          variant={variant}
          disabled={!enabled}
          aria-describedby={describedBy}
          aria-label={command.label}
          onClick={() => command.run(controller)}
        >
          {command.icon ? <Glyph name={command.icon} /> : null}
          {label === undefined ? null : <span className="tb-label">{label}</span>}
        </Button>
      )}
    </Tooltip>
  );
}

export function Header() {
  const controller = useController();
  const flags = useAppState((state) => IDS.map((id) => (COMMANDS[id].enabled(state) ? "1" : "0")).join(""));
  const doc = useAppState((state) => state.doc);
  const theme = useAppState((state) => state.theme);
  const show = useAppState((state) => state.layout.show);
  const on = (id: CommandId) => flags[IDS.indexOf(id)] === "1";
  const entry = (id: CommandId): MenuEntry => {
    const command = COMMANDS[id];
    return { label: command.label, icon: command.icon ? ICONS[command.icon] : undefined, disabled: !on(id), onSelect: () => command.run(controller) };
  };
  const file: ReadonlyArray<MenuEntry> = [
    entry("new"),
    entry("open"),
    menuSeparator,
    entry("save"),
    entry("saveAs"),
    menuSeparator,
    entry("exportFabric"),
    menuSeparator,
    entry("exit"),
  ];
  const edit: ReadonlyArray<MenuEntry> = [
    entry("undo"),
    entry("redo"),
    menuSeparator,
    entry("cut"),
    entry("copy"),
    entry("paste"),
    entry("duplicate"),
    entry("delete"),
    menuSeparator,
    entry("rename"),
    entry("selectAll"),
    menuSeparator,
    entry("fit"),
  ];
  const view: ReadonlyArray<MenuEntry> = [
    { label: "Light theme", checked: theme === "light", onSelect: () => controller.setTheme("light") },
    { label: "Dark theme", checked: theme === "dark", onSelect: () => controller.setTheme("dark") },
    menuSeparator,
    ...PANELS.map(([panel, label]): MenuEntry => ({ label, checked: show[panel], onSelect: () => controller.togglePanel(panel) })),
    menuSeparator,
    { label: "Reset layout", onSelect: () => controller.resetLayout() },
  ];
  const workflow: ReadonlyArray<MenuEntry> = [entry("run"), entry("runTo"), menuSeparator, entry("clearCache")];
  return (
    <div className="toolbar">
      <Menu label="File menu" items={file}>
        File
      </Menu>
      <Menu label="Edit menu" items={edit}>
        Edit
      </Menu>
      <Menu label="View menu" items={view}>
        View
      </Menu>
      <Menu label="Workflow menu" items={workflow}>
        Workflow
      </Menu>
      <span className="tb-sep" />
      <ToolButton id="undo" enabled={on("undo")} />
      <ToolButton id="redo" enabled={on("redo")} />
      <span className="tb-sep" />
      <ToolButton id="run" label="Run" variant="primary" enabled={on("run")} />
      <ToolButton id="runTo" label="Run to here" enabled={on("runTo")} />
      <span className="toolbar-title" aria-live="polite">
        {isDirty(doc) ? <span className="toolbar-dirty">●</span> : null}
        {doc.name}
      </span>
      <ToolButton id="exportFabric" label="Export to Fabric" enabled={on("exportFabric")} />
    </div>
  );
}
