/// docs/web/menu-rows.md
import type { MenuRow } from "./components/context-menu";
import { COMMANDS, hintOf, type CommandId } from "./commands";
import type { Controller } from "./controller";
import type { Point } from "./geometry";
import type { AppState } from "./store";

function row(id: CommandId, state: AppState, controller: Controller, separatorBefore = false): MenuRow {
  const command = COMMANDS[id];
  return {
    label: command.label,
    icon: command.icon ?? undefined,
    hint: hintOf(id),
    disabled: !command.enabled(state),
    separatorBefore,
    run: () => command.run(controller),
  };
}

export function cardRows(node: string, state: AppState, controller: Controller): MenuRow[] {
  const runTo = COMMANDS.runTo;
  return [
    {
      label: runTo.label,
      icon: "runTo",
      hint: hintOf("runTo"),
      disabled: state.run.running,
      run: () => void controller.run(node),
    },
    { ...row("rename", state, controller, true) },
    row("cut", state, controller, true),
    row("copy", state, controller),
    row("duplicate", state, controller),
    row("delete", state, controller),
  ];
}

export function wireRows(state: AppState, controller: Controller): MenuRow[] {
  return [{ ...row("delete", state, controller), label: "Delete connection" }];
}

export function emptyRows(at: Point, state: AppState, controller: Controller): MenuRow[] {
  return [
    { ...row("paste", state, controller), run: () => void controller.paste(at) },
    row("selectAll", state, controller),
    row("fit", state, controller, true),
  ];
}
