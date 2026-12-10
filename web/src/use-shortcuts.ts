/// docs/web/use-shortcuts.md
import { useEffect } from "react";
import { COMMANDS, commandFor } from "./commands";
import { useController } from "./store-react";

const TYPING = "input, textarea, select, [contenteditable=''], [contenteditable='true']";
export const CANVAS_SELECTOR = "[data-canvas]";

export function useShortcuts(): void {
  const controller = useController();
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented) {
        return;
      }
      const target = event.target instanceof Element ? event.target : null;
      const typing = target !== null && target.closest(TYPING) !== null;
      const inCanvas = target !== null && target.closest(CANVAS_SELECTOR) !== null;
      const id = commandFor(event, inCanvas, typing);
      if (id === null) {
        return;
      }
      event.preventDefault();
      const command = COMMANDS[id];
      if (command.enabled(controller.store.getState())) {
        command.run(controller);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [controller]);
}
