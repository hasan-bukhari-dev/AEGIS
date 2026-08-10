import { useEffect, useState } from "react";
import { CircleCheck, CircleX, LoaderCircle } from "lucide-react";
import { getHealth } from "../lib/api";

type State = "checking" | "online" | "offline";

export function BackendStatus() {
  const [state, setState] = useState<State>("checking");
  const [version, setVersion] = useState<string>("");

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 2500);
    getHealth(controller.signal)
      .then((result) => {
        setVersion(result.version);
        setState("online");
      })
      .catch(() => setState("offline"))
      .finally(() => window.clearTimeout(timer));
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, []);

  if (state === "checking") {
    return <div className="backend-status muted"><LoaderCircle size={14} className="spin" /> Checking core…</div>;
  }
  if (state === "offline") {
    return <div className="backend-status offline"><CircleX size={14} /> Core unavailable</div>;
  }
  return <div className="backend-status online"><CircleCheck size={14} /> Core online <span>· {version}</span></div>;
}
