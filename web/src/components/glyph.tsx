/// docs/web/components/glyph.md
import type { CSSProperties } from "react";
import type { IconName } from "../icons";
import { ICONS } from "../icons";

export function Svg({ svg, className, style }: { svg: string; className?: string; style?: CSSProperties }) {
  return (
    <span
      className={className ? "glyph " + className : "glyph"}
      style={style}
      aria-hidden="true"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}

export function Glyph({ name }: { name: IconName }) {
  return <Svg svg={ICONS[name]} />;
}
