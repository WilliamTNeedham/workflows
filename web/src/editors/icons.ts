/// docs/web/editors/icons.md
import add from "@assets/icons/add.svg?raw";
import checkMark from "@assets/icons/check_mark.svg?raw";
import minus from "@assets/icons/minus.svg?raw";
import chevronDown from "@assets/icons/chevron_down.svg?raw";
import chevronRight from "@assets/icons/chevron_right.svg?raw";
import dismiss from "@assets/icons/dismiss.svg?raw";
import expand from "@assets/icons/expand.svg?raw";
import search from "@assets/icons/search.svg?raw";
import deleteIcon from "@assets/icons/delete.svg?raw";
import sortAscending from "@assets/icons/sort_ascending.svg?raw";
import sortDescending from "@assets/icons/sort_descending.svg?raw";
import rename from "@assets/icons/rename.svg?raw";
import changeType from "@assets/icons/change_type.svg?raw";
import transform from "@assets/icons/transform.svg?raw";
import duplicate from "@assets/icons/duplicate.svg?raw";
import removeColumn from "@assets/icons/remove_column.svg?raw";
import keepColumn from "@assets/icons/keep_column.svg?raw";
import fillDown from "@assets/icons/fill_down.svg?raw";
import fillUp from "@assets/icons/fill_up.svg?raw";
import filter from "@assets/icons/filter.svg?raw";
import findReplace from "@assets/icons/find_replace.svg?raw";
import textToColumns from "@assets/icons/text_to_columns.svg?raw";
import more from "@assets/icons/more.svg?raw";
import unique from "@assets/icons/unique.svg?raw";
import duplicates from "@assets/icons/duplicates.svg?raw";
import groupBy from "@assets/icons/group_by.svg?raw";
import unpivot from "@assets/icons/unpivot.svg?raw";
import open from "@assets/icons/open.svg?raw";
import formula from "@assets/icons/formula.svg?raw";

export const EDITOR_ICONS = {
  add,
  checkMark,
  minus,
  chevronDown,
  chevronRight,
  dismiss,
  expand,
  search,
  delete: deleteIcon,
  sortAscending,
  sortDescending,
  rename,
  changeType,
  transform,
  duplicate,
  removeColumn,
  keepColumn,
  fillDown,
  fillUp,
  filter,
  findReplace,
  textToColumns,
  more,
  unique,
  duplicates,
  groupBy,
  unpivot,
  open,
  formula,
} as const;

export type EditorIcon = keyof typeof EDITOR_ICONS;
