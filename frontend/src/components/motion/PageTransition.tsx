import type { ReactNode } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { pageVariants } from "../../config/motion";

interface PageTransitionProps {
  pageKey: string;
  children: ReactNode;
}

export function PageTransition({ pageKey, children }: PageTransitionProps) {
  const shouldReduceMotion = useReducedMotion();

  if (shouldReduceMotion) {
    return <div className="page-transition-stage">{children}</div>;
  }

  return (
    <div className="page-transition-viewport">
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={pageKey}
          className="page-transition-stage"
          variants={pageVariants}
          initial="initial"
          animate="animate"
          exit="exit"
        >
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
