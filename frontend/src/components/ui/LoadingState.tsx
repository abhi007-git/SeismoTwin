import { Loader2 } from "lucide-react";
import { useReducedMotion } from "motion/react";

export interface LoadingStateProps {
  message?: string;
  variant?: "panel" | "skeleton" | "inline";
  lines?: number;
  compact?: boolean;
  className?: string;
}

const SKELETON_LINE_VARIANTS = [
  "st-skeleton-bar--wide",
  "st-skeleton-bar--medium",
  "st-skeleton-bar--short",
] as const;

export function LoadingState({
  message = "Loading telemetry…",
  variant = "panel",
  lines = 2,
  compact = false,
  className = "",
}: LoadingStateProps) {
  const shouldReduceMotion = useReducedMotion();
  const clampedLines = Math.max(0, Math.min(6, Math.trunc(lines)));

  if (variant === "inline") {
    return (
      <span
        role="status"
        aria-live="polite"
        aria-busy="true"
        className={`st-loading-inline ${className}`.trim()}
      >
        <Loader2
          size={14}
          className={shouldReduceMotion ? "" : "spin"}
          aria-hidden="true"
        />
        <span>{message}</span>
      </span>
    );
  }

  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      aria-label={message}
      className={[
        "panel-state",
        "st-loading-state",
        variant === "skeleton" ? "st-loading-skeleton-mode" : "",
        compact ? "st-loading-compact" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div className="st-loading-header">
        <Loader2
          size={15}
          className={shouldReduceMotion ? "" : "spin"}
          aria-hidden="true"
        />
        <span className="st-loading-message">{message}</span>
      </div>

      {clampedLines > 0 && (
        <div className="st-loading-skeleton" aria-hidden="true">
          {Array.from({ length: clampedLines }, (_, idx) => {
            const widthClass =
              SKELETON_LINE_VARIANTS[idx % SKELETON_LINE_VARIANTS.length];
            return (
              <span
                key={idx}
                className={`skeleton-value st-skeleton-bar ${widthClass}`}
              />
            );
          })}
        </div>
      )}
    </div>
  );
}
