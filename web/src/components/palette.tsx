/// docs/web/components/palette.md
import { useMemo, useState, type CSSProperties, type DragEvent } from "react";
import { ICONS } from "../icons";
import type { Tool } from "../protocol";
import { useAppState, useController } from "../store-react";
import { TOOL_MIME } from "./canvas";
import { Glyph, Svg } from "./glyph";
import { toneOf } from "./tool-tile";

function matches(tool: Tool, needle: string): boolean {
  return needle === "" || tool.label.toLowerCase().includes(needle) || tool.summary.toLowerCase().includes(needle);
}

function ToolButton({ tool, onAdd }: { tool: Tool; onAdd: (tool: Tool) => void }) {
  const start = (event: DragEvent) => {
    event.dataTransfer.setData(TOOL_MIME, tool.key);
    event.dataTransfer.effectAllowed = "copy";
  };
  return (
    <button type="button" className="palette-tool" draggable title={tool.summary} onDragStart={start} onDoubleClick={() => onAdd(tool)}>
      <Svg svg={tool.svg} className="palette-icon" />
      <span className="palette-label">{tool.label}</span>
    </button>
  );
}

export function Palette() {
  const controller = useController();
  const registry = useAppState((state) => state.registry);
  const [search, setSearch] = useState("");
  const [closed, setClosed] = useState<ReadonlySet<string>>(new Set());
  const needle = search.trim().toLowerCase();

  const groups = useMemo(
    () =>
      (registry?.categories ?? []).map((category) => ({
        category,
        tools: (registry?.tools ?? []).filter((tool) => tool.category === category && matches(tool, needle)),
      })),
    [registry, needle],
  );

  const toggle = (category: string) =>
    setClosed((previous) => {
      const next = new Set(previous);
      if (next.has(category)) next.delete(category);
      else next.add(category);
      return next;
    });

  return (
    <div className="palette">
      <div className="palette-search">
        <Svg svg={ICONS.search} className="palette-search-icon" />
        <input
          type="search"
          className="palette-input"
          aria-label="Search tools"
          placeholder="Search tools"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      <div className="palette-body">
        {groups.map(({ category, tools }) => {
          const open = needle !== "" || !closed.has(category);
          return tools.length === 0 ? null : (
            <section key={category} className="palette-group" style={{ "--tone": toneOf(category) } as CSSProperties}>
              <h2 className="palette-heading">
                <button type="button" className="palette-toggle" aria-expanded={open} onClick={() => toggle(category)}>
                  <span className={open ? "palette-chevron open" : "palette-chevron"}>
                    <Glyph name="chevronRight" />
                  </span>
                  <span className="palette-name">{category}</span>
                </button>
              </h2>
              {open ? (
                <div className="palette-list">
                  {tools.map((tool) => (
                    <ToolButton key={tool.key} tool={tool} onAdd={(chosen) => controller.addToolAtCenter(chosen.key)} />
                  ))}
                </div>
              ) : null}
            </section>
          );
        })}
        {needle !== "" && groups.every((group) => group.tools.length === 0) ? <p className="panel-notice">No tools match.</p> : null}
      </div>
    </div>
  );
}
