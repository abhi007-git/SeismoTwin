export type StatusTone = "ok" | "warn" | "error" | "neutral" | "accent";

interface StatusPillProps {
  tone?: StatusTone;
  label: string;
  title?: string;
}

export function StatusPill({ tone = "neutral", label, title }: StatusPillProps) {
  return (
    <span className={`sx-status-pill tone-${tone}`} title={title}>
      <span className="sx-status-dot" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
