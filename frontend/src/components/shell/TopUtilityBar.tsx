import type { RefObject } from "react";
import {
  Menu,
  Moon,
  RefreshCw,
  RotateCcw,
  Sun,
  Waves,
} from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { NavItemConfig, ThemeMode } from "../../types/dashboard";
import { API_BASE, formatCount } from "../../services/dashboardApi";
import { MOTION_EASE, MOTION_TRANSITIONS } from "../../config/motion";

interface TopUtilityBarProps {
  currentPage: NavItemConfig;
  theme: ThemeMode;
  onToggleTheme: () => void;
  onOpenMobileNav: () => void;
  mobileNavOpen?: boolean;
  mobileMenuButtonRef?: RefObject<HTMLButtonElement | null>;
  onRefresh: () => void;
  onResetLayout: () => void;
  showResetLayout: boolean;
  isLayoutModified: boolean;
  loading: boolean;
  apiOnline: boolean;
  apiStatusCode?: number | null;
  apiError: string;
  lastUpdated: string;
  buildingCount: number | null;
}

export function TopUtilityBar({
  currentPage,
  theme,
  onToggleTheme,
  onOpenMobileNav,
  mobileNavOpen = false,
  mobileMenuButtonRef,
  onRefresh,
  onResetLayout,
  showResetLayout,
  isLayoutModified,
  loading,
  apiOnline,
  apiStatusCode = null,
  apiError,
  lastUpdated,
  buildingCount,
}: TopUtilityBarProps) {
  const shouldReduceMotion = useReducedMotion();
  const endpointHost = API_BASE
    ? API_BASE.replace(/^https?:\/\//, "")
    : typeof window !== "undefined"
      ? window.location.host
      : "same-origin";

  const statusState = loading
    ? "syncing"
    : apiOnline
      ? "online"
      : "offline";

  const statusLabel = loading
    ? "SYNC"
    : apiOnline
      ? "LIVE"
      : apiStatusCode === 503
        ? "503 UNCONFIGURED"
        : apiError
          ? apiStatusCode
            ? `${apiStatusCode} OFFLINE`
            : "OFFLINE"
          : "WAIT";

  return (
    <header className="utility-bar">
      <div className="utility-capsule utility-left">
        <button
          ref={mobileMenuButtonRef}
          type="button"
          className="utility-icon-btn utility-mobile-menu"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
          aria-expanded={mobileNavOpen}
          aria-controls="observatory-nav-rail"
        >
          <Menu size={17} />
        </button>

        <div className="utility-brand">
          <Waves size={15} className="utility-brand-icon" aria-hidden="true" />
          <span className="utility-brand-name">SEISMOTWIN</span>
        </div>

        <span className="utility-divider" aria-hidden="true" />

        <div className="utility-breadcrumb" aria-label="Current module">
          <span className="utility-section">{currentPage.section}</span>
          <span aria-hidden="true">/</span>
          <AnimatePresence mode="wait" initial={false}>
            <motion.strong
              key={currentPage.id}
              initial={shouldReduceMotion ? false : { opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={shouldReduceMotion ? undefined : { opacity: 0, y: -4 }}
              transition={{ duration: 0.16, ease: MOTION_EASE }}
            >
              {currentPage.label}
            </motion.strong>
          </AnimatePresence>
        </div>
      </div>

      <div className="utility-capsule utility-right">
        <div
          className={`utility-api-status ${statusState}`}
          role="status"
          aria-live="polite"
          title={`API Endpoint: ${API_BASE || "/api/v1"}${lastUpdated ? ` · Synced ${lastUpdated}` : ""}`}
        >
          <span className="status-indicator" aria-hidden="true" />
          <span className="utility-api-host">{endpointHost}</span>
          <span className="utility-api-state">{statusLabel}</span>
          {buildingCount !== null && (
            <span className="utility-api-count">
              {formatCount(buildingCount)} bldgs
            </span>
          )}
        </div>

        {showResetLayout && (
          <motion.button
            type="button"
            className={`utility-text-btn ${isLayoutModified ? "is-highlighted" : ""}`}
            onClick={onResetLayout}
            whileTap={shouldReduceMotion ? undefined : { scale: 0.96 }}
            transition={MOTION_TRANSITIONS.springSnappy}
            aria-label="Reset floating panel layout"
            title="Reset floating panels to default corners"
          >
            <RotateCcw size={13} aria-hidden="true" />
            <span>Reset Layout</span>
          </motion.button>
        )}

        <motion.button
          type="button"
          className="utility-icon-btn"
          onClick={onRefresh}
          disabled={loading}
          whileTap={shouldReduceMotion ? undefined : { scale: 0.94 }}
          transition={MOTION_TRANSITIONS.springSnappy}
          aria-label="Refresh API telemetry"
          title="Refresh API telemetry"
        >
          <RefreshCw size={14} className={loading ? "spin" : ""} />
        </motion.button>

        <motion.button
          type="button"
          className="utility-theme-btn"
          onClick={onToggleTheme}
          whileTap={shouldReduceMotion ? undefined : { scale: 0.96 }}
          transition={MOTION_TRANSITIONS.springSnappy}
          aria-label={
            theme === "dark"
              ? "Switch to scientific light theme"
              : "Switch to observatory dark theme"
          }
          title={
            theme === "dark"
              ? "Switch to scientific light theme"
              : "Switch to observatory dark theme"
          }
        >
          {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
          <span>{theme === "dark" ? "LIGHT" : "DARK"}</span>
        </motion.button>
      </div>
    </header>
  );
}
