import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { Database } from "lucide-react";

export interface EmptyStateProps {
  title?: string;
  description: string;
  fieldName?: string;
  icon?: LucideIcon;
  action?: ReactNode;
  compact?: boolean;
  className?: string;
}

export function EmptyState({
  title,
  description,
  fieldName,
  icon: Icon = Database,
  action,
  compact = false,
  className = "",
}: EmptyStateProps) {
  return (
    <div
      className={[
        "panel-state",
        "st-empty-state",
        compact ? "st-empty-compact" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <Icon size={18} className="st-empty-icon" aria-hidden="true" />
      {title && <strong className="st-empty-title">{title}</strong>}
      <p className="st-empty-description">{description}</p>
      {fieldName && (
        <div className="st-empty-field">
          <span>Expected field:</span> <code>{fieldName}</code>
        </div>
      )}
      {action && <div className="st-empty-action">{action}</div>}
    </div>
  );
}
