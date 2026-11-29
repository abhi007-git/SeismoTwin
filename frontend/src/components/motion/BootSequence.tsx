import { useEffect } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Waves, ArrowRight } from "lucide-react";
import { BOOT_DURATION_MS, MOTION_EASE } from "../../config/motion";

interface BootSequenceProps {
  visible: boolean;
  onComplete: () => void;
}

export function BootSequence({ visible, onComplete }: BootSequenceProps) {
  const shouldReduceMotion = useReducedMotion();

  useEffect(() => {
    if (!visible) return;
    if (shouldReduceMotion) {
      onComplete();
      return;
    }

    const timer = window.setTimeout(onComplete, BOOT_DURATION_MS);

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onComplete();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [visible, shouldReduceMotion, onComplete]);

  if (shouldReduceMotion) {
    return null;
  }

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          className="boot-overlay"
          role="dialog"
          aria-modal="true"
          aria-label="SeismoTwin workspace initialization"
          initial={{ opacity: 1 }}
          exit={{
            opacity: 0,
            scale: 1.02,
            transition: { duration: 0.38, ease: MOTION_EASE },
          }}
        >
          <div className="boot-grid-plane" aria-hidden="true" />

          <motion.div
            className="boot-core"
            initial={{ opacity: 0, y: 14, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.5, ease: MOTION_EASE }}
          >
            <div className="boot-emblem" aria-hidden="true">
              <motion.span
                className="boot-ring boot-ring-outer"
                initial={{ scale: 0.72, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ duration: 0.7, ease: MOTION_EASE }}
              />
              <motion.span
                className="boot-ring boot-ring-inner"
                initial={{ scale: 0.6, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ duration: 0.6, delay: 0.12, ease: MOTION_EASE }}
              />
              <motion.div
                className="boot-mark"
                initial={{ scale: 0.8, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ duration: 0.45, delay: 0.08, ease: MOTION_EASE }}
              >
                <Waves size={26} strokeWidth={2} />
              </motion.div>
            </div>

            <motion.div
              className="boot-title"
              initial={{ opacity: 0, letterSpacing: "0.32em" }}
              animate={{ opacity: 1, letterSpacing: "0.22em" }}
              transition={{ duration: 0.65, delay: 0.18, ease: MOTION_EASE }}
            >
              SEISMOTWIN
            </motion.div>

            <motion.div
              className="boot-subtitle"
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, delay: 0.34, ease: MOTION_EASE }}
            >
              GEOSPATIAL EARTHQUAKE INTELLIGENCE PLATFORM
            </motion.div>

            <div className="boot-sweep-track" aria-hidden="true">
              <motion.div
                className="boot-sweep-bar"
                initial={{ scaleX: 0 }}
                animate={{ scaleX: 1 }}
                transition={{
                  duration: (BOOT_DURATION_MS - 350) / 1000,
                  delay: 0.2,
                  ease: [0.22, 1, 0.36, 1],
                }}
              />
            </div>

            <motion.button
              type="button"
              className="boot-skip-button"
              onClick={onComplete}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.3, delay: 0.25 }}
            >
              <span>ENTER COMMAND CENTRE</span>
              <ArrowRight size={13} aria-hidden="true" />
            </motion.button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
