/// docs/web/store-react.md
import { createContext, useContext, useSyncExternalStore, type ReactNode } from "react";
import type { Controller } from "./controller";
import type { AppState } from "./store";

const ControllerContext = createContext<Controller | null>(null);

export function ControllerProvider({ controller, children }: { controller: Controller; children: ReactNode }) {
  return <ControllerContext.Provider value={controller}>{children}</ControllerContext.Provider>;
}

export function useController(): Controller {
  const controller = useContext(ControllerContext);
  if (controller === null) {
    throw new Error("useController needs a ControllerProvider");
  }
  return controller;
}

export function useAppState<T>(select: (state: AppState) => T): T {
  const { store } = useController();
  return useSyncExternalStore(store.subscribe, () => select(store.getState()));
}
