import type { ReactNode } from "react";
import { ChevronRight } from "lucide-react";

interface DisclosurePanelProps {
  title: string;
  summary?: string;
  defaultOpen?: boolean;
  children: ReactNode;
}

export function DisclosurePanel({
  title,
  summary,
  defaultOpen = false,
  children,
}: DisclosurePanelProps) {
  return (
    <details className="sx-disclosure" open={defaultOpen}>
      <summary className="sx-disclosure-summary">
        <ChevronRight size={15} className="sx-disclosure-icon" aria-hidden="true" />
        <span className="sx-disclosure-title">{title}</span>
        {summary && <span className="sx-disclosure-meta">{summary}</span>}
      </summary>
      <div className="sx-disclosure-body">{children}</div>
    </details>
  );
}
