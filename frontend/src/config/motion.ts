import type { Transition, Variants } from "motion/react";

export const MOTION_EASE = [0.16, 1, 0.3, 1] as const;
export const MOTION_EXIT_EASE = [0.4, 0, 1, 1] as const;

export const MOTION_TRANSITIONS = {
  page: {
    duration: 0.28,
    ease: MOTION_EASE,
  } satisfies Transition,
  pageExit: {
    duration: 0.18,
    ease: MOTION_EXIT_EASE,
  } satisfies Transition,
  reveal: {
    duration: 0.42,
    ease: MOTION_EASE,
  } satisfies Transition,
  springSnappy: {
    type: "spring",
    stiffness: 420,
    damping: 34,
    mass: 0.85,
  } satisfies Transition,
  springNav: {
    type: "spring",
    stiffness: 460,
    damping: 36,
  } satisfies Transition,
};

export const pageVariants: Variants = {
  initial: {
    opacity: 0,
    y: 14,
    scale: 0.992,
  },
  animate: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: MOTION_TRANSITIONS.page,
  },
  exit: {
    opacity: 0,
    y: -8,
    scale: 1.006,
    transition: MOTION_TRANSITIONS.pageExit,
  },
};

export const revealVariants: Variants = {
  hidden: {
    opacity: 0,
    y: 16,
    scale: 0.99,
  },
  visible: (delay = 0) => ({
    opacity: 1,
    y: 0,
    scale: 1,
    transition: {
      ...MOTION_TRANSITIONS.reveal,
      delay,
    },
  }),
};

export const BOOT_DURATION_MS = 2300;
export const BOOT_SESSION_KEY = "seismotwin_boot_seen_v1";
