/// docs/web/components/notifier.md
import { useEffect } from "react";
import { useToast } from "@uiwork/toast/toast";
import { useAppState } from "../store-react";

const DURATION = 5000;

export function Notifier() {
  const notice = useAppState((state) => state.notice);
  const toast = useToast();
  useEffect(() => {
    if (notice !== null) {
      toast({ message: notice.text, tone: notice.tone, duration: DURATION });
    }
  }, [notice, toast]);
  return null;
}
