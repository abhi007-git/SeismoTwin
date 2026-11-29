import { motion, useReducedMotion } from "motion/react";
import type { LucideIcon } from "lucide-react";
import { MOTION_EASE, MOTION_TRANSITIONS } from "../../config/motion";
import {
  AnimatedNumber,
  type AnimatedNumberFormat,
} from "../motion/AnimatedNumber";

export type MetricAccent = "cyan" | "teal" | "amber" | "indigo";

interface MetricCardProps {
  label: string;
  value: number | null | undefined;
  format?: AnimatedNumberFormat;
  decimals?: number;
  sublabel: string;
  secondaryStats?: { label: string; value: string }[];
  delta?: { label: string; tone: "positive" | "negative" | "neutral" };
  icon: LucideIcon;
  accent?: MetricAccent;
  loading?: boolean;
  index?: number;
}

export function MetricCard({
  label,
  value,
  format = "integer",
  decimals,
  sublabel,
  secondaryStats,
  delta,
  icon: Icon,
  accent = "cyan",
  loading = false,
  index = 0,
}: MetricCardProps) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <motion.article
      className={`metric-card accent-${accent}`}
      initial={shouldReduceMotion ? false : { opacity: 0, y: 14, scale: 0.988 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      whileHover={shouldReduceMotion ? undefined : { y: -2 }}
      transition={{
        duration: 0.36,
        delay: shouldReduceMotion ? 0 : 0.06 + index * 0.055,
        ease: MOTION_EASE,
        y: MOTION_TRANSITIONS.springSnappy,
      }}
    >
      <div className="metric-card-header">
        <span className="metric-label">{label}</span>
        <span className="metric-icon" aria-hidden="true">
          <Icon size={16} strokeWidth={1.9} />
        </span>
      </div>

      <div className="metric-value-row">
        {loading ? (
          <span className="skeleton-value" aria-label="Loading metric" />
        ) : (
          <AnimatedNumber
            value={value}
            format={format}
            decimals={decimals}
            className="metric-value"
          />
        )}
        {delta && !loading && (
          <span className={`metric-delta delta-${delta.tone}`}>
            {delta.label}
          </span>
        )}
      </div>

      <div className="metric-sublabel">{sublabel}</div>

      {secondaryStats && secondaryStats.length > 0 && (
        <div className="metric-footer">
          {secondaryStats.map((stat) => (
            <div className="metric-stat" key={stat.label}>
              <span>{stat.label}</span>
              <strong>{loading ? "—" : stat.value}</strong>
            </div>
          ))}
        </div>
      )}
    </motion.article>
  );
}
