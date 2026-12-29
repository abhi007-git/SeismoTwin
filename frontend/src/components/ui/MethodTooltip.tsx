import { useState } from "react";
import { HelpCircle, X } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";

export interface MethodTooltipProps {
  term: string;
  plain: string;
  technical?: string;
}

/**
 * Accessible inline plain-language helper ("Uncertainty: how unsure the model is...")
 * with an expandable technical explanation on click — zero hover-only traps.
 */
export function MethodTooltip({ term, plain, technical }: MethodTooltipProps) {
  const [open, setOpen] = useState(false);
  const reduce = useReducedMotion();

  return (
    <span className="sx-help-wrap">
      <button
        type="button"
        className="sx-help-btn"
        aria-expanded={open}
        aria-label={`Explain ${term}`}
        onClick={() => setOpen((v) => !v)}
      >
        <HelpCircle size={13} aria-hidden="true" />
      </button>
      <AnimatePresence>
        {open && (
          <motion.span
            role="note"
            className="sx-help-pop"
            initial={reduce ? false : { opacity: 0, y: 4, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={reduce ? undefined : { opacity: 0, y: 2 }}
            transition={{ duration: 0.14 }}
          >
            <span className="sx-help-pop-head">
              <strong>{term}</strong>
              <button
                type="button"
                className="sx-help-close"
                aria-label="Close explanation"
                onClick={() => setOpen(false)}
              >
                <X size={12} aria-hidden="true" />
              </button>
            </span>
            <span className="sx-help-plain">{plain}</span>
            {technical && <span className="sx-help-tech">{technical}</span>}
          </motion.span>
        )}
      </AnimatePresence>
    </span>
  );
}
