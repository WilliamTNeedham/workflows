/// docs/web/app.md
import { useEffect, useMemo, type CSSProperties } from "react";
import { AppShell } from "@uiwork/app-shell/app-shell";
import { Theme } from "@uiwork/theme/theme";
import { Toaster } from "@uiwork/toast/toast";
import { Header } from "./components/header";
import { Notifier } from "./components/notifier";
import { Palette } from "./components/palette";
import { Splitter } from "./components/splitter";
import { Workspace } from "./components/workspace";
import { Controller } from "./controller";
import { Store } from "./store";
import { ControllerProvider, useAppState, useController } from "./store-react";
import themes from "./themes.json";
import { useShortcuts } from "./use-shortcuts";

const NARROW = "(max-width: 24rem)";

function Failed() {
  const failure = useAppState((state) => state.failure);
  return (
    <main className="startup" role="alert">
      <h1>Workflow could not start</h1>
      <p>{failure?.text}</p>
    </main>
  );
}

function Shell() {
  const controller = useController();
  const layout = useAppState((state) => state.layout);
  useShortcuts();
  const style = { display: "contents", "--side-width": (layout.show.side ? layout.side : 0) + "px" } as CSSProperties;
  return (
    <div style={style}>
      <AppShell
        header={<Header />}
        sidebar={() =>
          layout.show.side ? (
            <div className="side">
              <Palette />
              <Splitter axis="x" label="Resize Tools" onResize={(delta) => controller.setLayout({ side: layout.side + delta })} />
            </div>
          ) : null
        }
        narrowQuery={NARROW}
        navigationLabel="Tools"
        openLabel="Open tools"
        closeLabel="Close tools"
      >
        <main id="main" tabIndex={-1} className="main">
          <Workspace />
        </main>
      </AppShell>
    </div>
  );
}

function Content() {
  const phase = useAppState((state) => state.phase);
  if (phase === "failed") {
    return <Failed />;
  }
  if (phase === "connecting") {
    return <main className="startup">Connecting…</main>;
  }
  return <Shell />;
}

function Themed() {
  const theme = useAppState((state) => state.theme);
  return <Theme themes={themes} name={theme} />;
}

export function App() {
  const controller = useMemo(() => new Controller(new Store()), []);
  useEffect(() => {
    void controller.start();
  }, [controller]);
  return (
    <ControllerProvider controller={controller}>
      <Themed />
      <Toaster label="Notifications" closeLabel="Dismiss">
        <Notifier />
        <Content />
      </Toaster>
    </ControllerProvider>
  );
}
