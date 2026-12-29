import type { ReactNode } from "react";
import { DisclosurePanel } from "./DisclosurePanel";

interface ChartCardProps {
  title: string;
  interpretation: string;
  unit?: string;
  actions?: ReactNode;
  children: ReactNode;
  tableAlternative?: ReactNode;
  tableLabel?: string;
  limitation?: string;
}

export function ChartCard({
  title,
  interpretation,
  unit,
  actions,
  children,
  tableAlternative,
  tableLabel = "View underlying data table",
  limitation,
}: ChartCardProps) {
  return (
    <section className="sx-card">
      <div className="sx-card-head">
        <div>
          <h2 className="sx-card-title">{title}</h2>
          <p className="sx-card-desc">
            {interpretation}
            {unit ? <span className="sx-unit-tag"> · {unit}</span> : null}
          </p>
        </div>
        {actions && <div className="sx-card-actions">{actions}</div>}
      </div>
      <div className="sx-chart-body">{children}</div>
      {limitation && <p className="sx-chart-note">{limitation}</p>}
      {tableAlternative && (
        <div className="sx-chart-alt">
          <DisclosurePanel title={tableLabel}>{tableAlternative}</DisclosurePanel>
        </div>
      )}
    </section>
  );
}
