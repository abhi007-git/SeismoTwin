import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Compass,
  FlaskConical,
  Layers,
  LayoutDashboard,
  ListChecks,
  X,
} from "lucide-react";
import type { PrimaryNavId } from "../../config/navigation";

const TOUR_STEPS: Array<{
  nav: PrimaryNavId;
  title: string;
  plain: string;
  action: string;
  Icon: typeof LayoutDashboard;
}> = [
  {
    nav: "overview",
    title: "1. Understand the study",
    plain:
      "Start with the 30,122 buildings across Antakya, Jindires, and Nurdagi, plus honest headline findings on model accuracy and uncertainty.",
    action: "Open Overview",
    Icon: LayoutDashboard,
  },
  {
    nav: "explore",
    title: "2. Explore the map & uncertainty",
    plain:
      "Switch layers between Damage Class, Uncertainty (how unsure the model is), MLP vs. GCN Disagreement, and 50m nearby connections.",
    action: "Open Explore",
    Icon: Compass,
  },
  {
    nav: "assess",
    title: "3. Assess & explain a building",
    plain:
      "Select any building to see its recorded label, MLP & GCN predictions, live feature-sensitivity explanation, and 50m neighbor network.",
    action: "Open Assess",
    Icon: Layers,
  },
  {
    nav: "prioritise",
    title: "4. Prioritise & compare strategies",
    plain:
      "Rank buildings under a limited inspection budget and compare up to 6 strategies side by side using identical constraints and Jaccard overlap.",
    action: "Open Prioritise",
    Icon: ListChecks,
  },
  {
    nav: "simulate",
    title: "5. Simulate conditional scenarios",
    plain:
      "Run real background simulations over the 50m proximity graph to test how inspection strategies behave under assumed propagation rules.",
    action: "Open Simulate",
    Icon: FlaskConical,
  },
  {
    nav: "research",
    title: "6. Verify scientific evidence",
    plain:
      "Inspect confusion matrices, feature & loss ablations, fold-by-fold variance, 720 max-T tests, external matching confidence, and limitations.",
    action: "Open Research",
    Icon: BookOpen,
  },
];

export const TOUR_STORAGE_KEY = "seismotwin.tour.dismissed.v3";

export function FirstVisitTour({
  open,
  onClose,
  onNavigate,
}: {
  open: boolean;
  onClose: () => void;
  onNavigate: (navId: PrimaryNavId) => void;
}) {
  const [stepIdx, setStepIdx] = useState(0);
  const reduce = useReducedMotion();
  const step = TOUR_STEPS[stepIdx];
  const Icon = step.Icon;

  const dismiss = () => {
    try {
      window.localStorage.setItem(TOUR_STORAGE_KEY, "1");
    } catch {
      // ignore storage errors
    }
    onClose();
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="sx-tour-backdrop"
          initial={reduce ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduce ? undefined : { opacity: 0 }}
          transition={{ duration: 0.16 }}
          onClick={dismiss}
        >
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-labelledby="sx-tour-title"
            className="sx-tour-card"
            initial={reduce ? false : { opacity: 0, y: 12, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={reduce ? undefined : { opacity: 0, y: 8 }}
            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="sx-tour-head">
              <span className="sx-tour-kicker">Quick guide · {stepIdx + 1} of {TOUR_STEPS.length}</span>
              <button
                type="button"
                className="sx-icon-btn"
                aria-label="Dismiss guide"
                onClick={dismiss}
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>

            <div className="sx-tour-body">
              <div className="sx-tour-icon">
                <Icon size={22} aria-hidden="true" />
              </div>
              <h2 id="sx-tour-title">{step.title}</h2>
              <p>{step.plain}</p>
              <button
                type="button"
                className="sx-link-btn"
                onClick={() => {
                  onNavigate(step.nav);
                  dismiss();
                }}
              >
                {step.action} →
              </button>
            </div>

            <div className="sx-tour-dots" aria-label="Tour progress">
              {TOUR_STEPS.map((s, i) => (
                <button
                  key={s.nav}
                  type="button"
                  aria-label={`Step ${i + 1}: ${s.title}`}
                  className={`sx-tour-dot ${i === stepIdx ? "is-active" : ""}`}
                  onClick={() => setStepIdx(i)}
                />
              ))}
            </div>

            <div className="sx-tour-foot">
              <button type="button" className="sx-btn" onClick={dismiss}>
                Skip guide
              </button>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="sx-btn"
                  disabled={stepIdx === 0}
                  onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
                >
                  <ArrowLeft size={14} aria-hidden="true" />
                  <span>Back</span>
                </button>
                {stepIdx < TOUR_STEPS.length - 1 ? (
                  <button
                    type="button"
                    className="sx-btn sx-btn-primary"
                    onClick={() => setStepIdx((i) => Math.min(TOUR_STEPS.length - 1, i + 1))}
                  >
                    <span>Next</span>
                    <ArrowRight size={14} aria-hidden="true" />
                  </button>
                ) : (
                  <button type="button" className="sx-btn sx-btn-primary" onClick={dismiss}>
                    <span>Finish</span>
                  </button>
                )}
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
