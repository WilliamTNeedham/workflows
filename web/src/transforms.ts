/// docs/web/transforms.md
import { fieldReference, textLiteral } from "./formula";

export type Ask = "none" | "digits" | "separator";

export interface Transform {
  label: string;
  template: string;
  ask: Ask;
}

export const FIELD_MARK = "{field}";
export const ARG_MARK = "{arg}";
const MARKS = /\{field\}|\{arg\}/g;
export const DEFAULT_SEPARATOR = ", ";
export const DIGITS_RANGE = [-15, 15] as const;
export const PARSE_JSON = "Parse JSON";

function make(label: string, template: string, ask: Ask = "none"): Transform {
  return { label, template, ask };
}

const DATE_TRANSFORMS: readonly Transform[] = [
  make("Year", "Year({field})"),
  make("Month", "Month({field})"),
  make("Day", "Day({field})"),
  make("Quarter", "Quarter({field})"),
  make("Week of year", "WeekOfYear({field})"),
  make("Day of week", "Weekday({field})"),
  make("Day name", "DayName({field})"),
  make("Month name", "MonthName({field})"),
  make("Start of month", "StartOfMonth({field})"),
  make("End of month", "EndOfMonth({field})"),
];

export const TRANSFORMS: Readonly<Record<string, readonly Transform[]>> = {
  Text: [
    make("lowercase", "Lower({field})"),
    make("UPPERCASE", "Upper({field})"),
    make("Capitalize each word", "Title({field})"),
    make("Trim", "Trim({field})"),
    make("Clean", "Clean({field})"),
    make("Length", "Length({field})"),
  ],
  Number: [
    make("Round…", "Round({field}, {arg})", "digits"),
    make("Round up", "Ceil({field})"),
    make("Round down", "Floor({field})"),
    make("Absolute value", "Abs({field})"),
    make("Square root", "Sqrt({field})"),
  ],
  Date: DATE_TRANSFORMS,
  "Date/Time": [
    make("Date only", "DateOnly({field})"),
    make("Time only", "TimeOnly({field})"),
    make("Hour", "Hour({field})"),
    make("Minute", "Minute({field})"),
    ...DATE_TRANSFORMS,
  ],
  Time: [make("Hour", "Hour({field})"), make("Minute", "Minute({field})"), make("Second", "Second({field})")],
  Duration: [
    make("Total days", "TotalDays({field})"),
    make("Total hours", "TotalHours({field})"),
    make("Total minutes", "TotalMinutes({field})"),
    make("Total seconds", "TotalSeconds({field})"),
  ],
  "True/False": [make("Invert", "Not({field})"), make("To text", "ToString({field})")],
  Record: [make("To JSON text", "JsonEncode({field})")],
  List: [
    make("Extract values…", "ListJoin({field}, {arg})", "separator"),
    make("Count items", "ListLength({field})"),
  ],
};

export const LIST_TRANSFORMS: readonly Transform[] = TRANSFORMS["List"] ?? [];

export function transformExpression(transform: Transform, field: string, arg = ""): string {
  return transform.template.replace(MARKS, (mark) => (mark === FIELD_MARK ? fieldReference(field) : arg));
}

export function argumentText(transform: Transform, entered: string): string {
  return transform.ask === "separator" ? textLiteral(entered) : entered;
}
