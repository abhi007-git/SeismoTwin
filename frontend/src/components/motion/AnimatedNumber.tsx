import { useEffect, useRef } from "react";
import { animate, useReducedMotion } from "motion/react";

export type AnimatedNumberFormat = "integer" | "percent" | "decimal";

interface AnimatedNumberProps {
  value: number | null | undefined;
  format?: AnimatedNumberFormat;
  decimals?: number;
  className?: string;
}

function formatNumericValue(
  val: number,
  format: AnimatedNumberFormat,
  decimals: number,
): string {
  if (!Number.isFinite(val)) return "—";

  if (format === "integer") {
    return new Intl.NumberFormat("en-US").format(Math.round(val));
  }
  if (format === "percent") {
    return `${(val * 100).toFixed(decimals)}%`;
  }
  return val.toFixed(decimals);
}

export function AnimatedNumber({
  value,
  format = "integer",
  decimals = format === "percent" ? 1 : format === "decimal" ? 3 : 0,
  className,
}: AnimatedNumberProps) {
  const shouldReduceMotion = useReducedMotion();
  const spanRef = useRef<HTMLSpanElement | null>(null);
  const committedValueRef = useRef<number | null>(null);

  const isValid = typeof value === "number" && Number.isFinite(value);
  const formattedTarget = isValid
    ? formatNumericValue(value, format, decimals)
    : "—";

  useEffect(() => {
    const node = spanRef.current;
    if (!node) return;

    if (!isValid || value === null || value === undefined) {
      committedValueRef.current = null;
      node.textContent = "—";
      return;
    }

    if (shouldReduceMotion) {
      committedValueRef.current = value;
      node.textContent = formattedTarget;
      return;
    }

    if (committedValueRef.current === value) {
      node.textContent = formattedTarget;
      return;
    }

    const fromValue = committedValueRef.current ?? 0;

    const controls = animate(fromValue, value, {
      duration: 0.72,
      ease: [0.16, 1, 0.3, 1],
      onUpdate(latest) {
        if (spanRef.current) {
          spanRef.current.textContent = formatNumericValue(
            latest,
            format,
            decimals,
          );
        }
      },
      onComplete() {
        committedValueRef.current = value;
        if (spanRef.current) {
          spanRef.current.textContent = formattedTarget;
        }
      },
    });

    return () => {
      controls.stop();
    };
  }, [value, isValid, format, decimals, formattedTarget, shouldReduceMotion]);

  return (
    <span ref={spanRef} className={className}>
      {formattedTarget}
    </span>
  );
}
