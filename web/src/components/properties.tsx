/// docs/web/components/properties.md
import { useEffect, useRef } from "react";
import { Caption, TextInput } from "../editors/controls";
import { SettingsForm } from "../editors/settings-form";
import { useAppState, useController } from "../store-react";
import { ToolTile } from "./tool-tile";

const NOTHING = "Select a tool on the canvas to see its properties.";
const HELP = "Drag tools in from the Tools panel, then drag from a tool's right-hand port to another tool's left-hand port to connect them.";
const NAME_LABEL = "Name";
const NAME_SIZE = 32;
let handled = 0;

export function Properties() {
  const controller = useController();
  const selection = useAppState((state) => state.selection);
  const workflow = useAppState((state) => state.doc.workflow);
  const tools = useAppState((state) => state.tools);
  const rename = useAppState((state) => state.rename);
  const name = useRef<HTMLInputElement>(null);
  const only = selection.size === 1 ? [...selection][0] : undefined;
  const node = workflow.nodes.find((candidate) => candidate.id === only);
  const tool = node ? tools.get(node.tool) : undefined;

  useEffect(() => {
    if (rename !== handled && name.current !== null) {
      handled = rename;
      name.current.focus();
      name.current.select();
    }
  }, [rename, node?.id]);

  if (selection.size > 1) {
    return <p className="panel-notice">{selection.size} tools selected.</p>;
  }
  if (node === undefined || tool === undefined) {
    return (
      <div className="properties-empty">
        <p>{NOTHING}</p>
        <p className="faint">{HELP}</p>
      </div>
    );
  }
  return (
    <div className="properties" key={node.id}>
      <header className="properties-head">
        <ToolTile tool={tool} size={NAME_SIZE} />
        <div className="properties-title">
          <h2>{tool.label}</h2>
          <p>{tool.summary}</p>
        </div>
      </header>
      <section className="setting">
        <Caption>{NAME_LABEL}</Caption>
        <TextInput ref={name} value={node.note} placeholder={tool.label} aria-label={NAME_LABEL} onChange={(note) => controller.editNode(node.id, { note })} />
      </section>
      <SettingsForm node={node} tool={tool} />
    </div>
  );
}
