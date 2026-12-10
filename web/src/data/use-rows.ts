/// docs/web/data/use-rows.md
import { useCallback, useRef, useState } from "react";
import type { Row } from "../components/data-grid";
import { PAGE_ROWS } from "../format";
import type { Cell, Frame } from "../protocol";
import { useController } from "../store-react";

interface Loaded {
  frame: Frame | undefined;
  pages: ReadonlyMap<number, Cell[][]>;
}

export function useRows(node: string | null, port: string | null, frame: Frame | undefined, full: boolean): { rowAt: (index: number) => Row; onRange: (first: number, last: number) => void } {
  const controller = useController();
  const [loaded, setLoaded] = useState<Loaded>({ frame, pages: new Map() });
  const asked = useRef<{ frame: Frame | undefined; pages: Set<number> }>({ frame, pages: new Set() });
  const pages = loaded.frame === frame ? loaded.pages : new Map<number, Cell[][]>();

  const rowAt = useCallback(
    (index: number): Row => {
      if (frame === undefined) {
        return undefined;
      }
      if (!full || index < frame.rows.length) {
        return frame.rows[index];
      }
      return pages.get(Math.floor(index / PAGE_ROWS))?.[index % PAGE_ROWS];
    },
    [frame, full, pages],
  );

  const onRange = useCallback(
    (first: number, last: number) => {
      if (!full || frame === undefined || node === null || port === null) {
        return;
      }
      if (asked.current.frame !== frame) {
        asked.current = { frame, pages: new Set() };
      }
      for (let page = Math.floor(first / PAGE_ROWS); page <= Math.floor((last - 1) / PAGE_ROWS); page += 1) {
        if (page * PAGE_ROWS < frame.rows.length || asked.current.pages.has(page) || page * PAGE_ROWS >= frame.height) {
          continue;
        }
        asked.current.pages.add(page);
        void controller
          .host()
          .resultRows({ node, port, offset: page * PAGE_ROWS, limit: PAGE_ROWS })
          .then((reply) => {
            if (reply.ok) {
              setLoaded((current) => {
                const base = current.frame === frame ? current.pages : new Map<number, Cell[][]>();
                return { frame, pages: new Map(base).set(page, reply.frame.rows) };
              });
            }
          });
      }
    },
    [controller, frame, full, node, port],
  );

  return { rowAt, onRange };
}
