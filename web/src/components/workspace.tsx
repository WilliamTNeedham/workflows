/// docs/web/components/workspace.md
import type { CSSProperties } from "react";
import { useAppState, useController } from "../store-react";
import { Canvas } from "./canvas";
import { DataPanel } from "./data-panel";
import { Properties } from "./properties";
import { Splitter } from "./splitter";

export function Workspace() {
  const controller = useController();
  const layout = useAppState((state) => state.layout);
  const style = { "--properties-width": layout.properties + "px", "--bottom-height": layout.bottom + "px" } as CSSProperties;
  return (
    <div className="workspace" style={style}>
      <div className="workspace-top">
        <section className="card canvas-card" aria-label="Canvas">
          <Canvas />
        </section>
        {layout.show.properties ? (
          <>
            <Splitter axis="x" label="Resize Properties" onResize={(delta) => controller.setLayout({ properties: layout.properties - delta })} />
            <section className="card properties-card" aria-label="Properties">
              <h2 className="card-title">Properties</h2>
              <div className="card-body">
                <Properties />
              </div>
            </section>
          </>
        ) : null}
      </div>
      {layout.show.bottom ? (
        <>
          <Splitter axis="y" label="Resize Data" onResize={(delta) => controller.setLayout({ bottom: layout.bottom - delta })} />
          <section className="card data-card" aria-label="Data">
            <DataPanel />
          </section>
        </>
      ) : null}
    </div>
  );
}
