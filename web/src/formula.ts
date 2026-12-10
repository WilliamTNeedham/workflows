/// docs/web/formula.md
export function fieldReference(name: string): string {
  return "[" + name.replaceAll("]", "]]") + "]";
}

export function textLiteral(value: string): string {
  return "'" + value.replaceAll("'", "''") + "'";
}
