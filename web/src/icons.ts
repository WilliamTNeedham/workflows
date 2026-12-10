/// docs/web/icons.md
import run from "@assets/icons/run.svg?raw";
import runTo from "@assets/icons/run_to.svg?raw";
import newIcon from "@assets/icons/new.svg?raw";
import open from "@assets/icons/open.svg?raw";
import save from "@assets/icons/save.svg?raw";
import search from "@assets/icons/search.svg?raw";
import chevronDown from "@assets/icons/chevron_down.svg?raw";
import more from "@assets/icons/more.svg?raw";
import fit from "@assets/icons/fit.svg?raw";
import exportIcon from "@assets/icons/export.svg?raw";
import dismiss from "@assets/icons/dismiss.svg?raw";
import undo from "@assets/icons/undo.svg?raw";
import redo from "@assets/icons/redo.svg?raw";
import cut from "@assets/icons/cut.svg?raw";
import copy from "@assets/icons/copy.svg?raw";
import paste from "@assets/icons/paste.svg?raw";
import duplicate from "@assets/icons/duplicate.svg?raw";
import remove from "@assets/icons/delete.svg?raw";
import rename from "@assets/icons/rename.svg?raw";
import selectAll from "@assets/icons/select_all.svg?raw";
import chevronRight from "@assets/icons/chevron_right.svg?raw";

export const ICONS = { run, runTo, export: exportIcon, new: newIcon, open, save, search, chevronDown, more, fit, dismiss, undo, redo, cut, copy, paste, duplicate, remove, rename, selectAll, chevronRight } as const;

export type IconName = keyof typeof ICONS;
