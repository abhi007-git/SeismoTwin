import { useState } from "react";
import {
  BrainCircuit,
  ChevronRight,
  FileText,
  Gauge,
  Map as MapIcon,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Target,
  Waves,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { LayoutGroup, motion, useReducedMotion } from "motion/react";
import type { PageId } from "../../types/dashboard";
import { NAV_ITEMS } from "../../config/navigation";
import { MOTION_TRANSITIONS } from "../../config/motion";

const NAV_ICONS: Record<PageId, LucideIcon> = {
  overview: Gauge,
  "spatial-explorer": MapIcon,
  "damage-intelligence": BrainCircuit,
  "inspection-intelligence": Target,
  "simulation-laboratory": Network,
  "research-evidence": FileText,
};

interface FloatingNavRailProps {
  activePage: PageId;
  onSelectPage: (page: PageId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function FloatingNavRail({
  activePage,
  onSelectPage,
  mobileOpen,
  onCloseMobile,
}: FloatingNavRailProps) {
  const shouldReduceMotion = useReducedMotion();
  const [pinnedExpanded, setPinnedExpanded] = useState(false);
  const [hovered, setHovered] = useState(false);

  const isExpanded = pinnedExpanded || hovered || mobileOpen;

  return (
    <aside
      className={`nav-rail ${isExpanded ? "nav-rail-expanded" : ""} ${
        mobileOpen ? "nav-rail-mobile-open" : ""
      }`}
      aria-label="Primary observatory navigation"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <div className="nav-rail-header">
        <div className="rail-brand-mark" aria-hidden="true">
          <Waves size={16} strokeWidth={2.2} />
        </div>
        {isExpanded && (
          <div className="rail-brand-text">
            <span>SEISMOTWIN</span>
            <small>OBSERVATORY</small>
          </div>
        )}
        <button
          type="button"
          className="rail-pin-button"
          onClick={() => setPinnedExpanded((prev) => !prev)}
          aria-label={
            pinnedExpanded ? "Collapse navigation rail" : "Pin navigation rail open"
          }
          title={pinnedExpanded ? "Collapse rail" : "Pin rail open"}
        >
          {pinnedExpanded ? (
            <PanelLeftClose size={14} />
          ) : (
            <PanelLeftOpen size={14} />
          )}
        </button>
        <button
          type="button"
          className="rail-mobile-close"
          onClick={onCloseMobile}
          aria-label="Close navigation drawer"
        >
          <X size={16} />
        </button>
      </div>

      <LayoutGroup id="observatory-nav-rail">
        <nav className="nav-rail-list" aria-label="Observatory modules">
          {NAV_ITEMS.map((item, idx) => {
            const Icon = NAV_ICONS[item.id];
            const isActive = activePage === item.id;
            const shortcut = idx + 1;

            return (
              <button
                key={item.id}
                type="button"
                className={`rail-item ${isActive ? "rail-item-active" : ""}`}
                onClick={() => onSelectPage(item.id)}
                aria-current={isActive ? "page" : undefined}
                aria-label={`${item.label} (Shortcut ${shortcut})`}
                title={`${item.label} (${shortcut})`}
              >
                {isActive && (
                  <motion.span
                    layoutId="observatory-nav-pill"
                    className="rail-active-pill"
                    transition={
                      shouldReduceMotion
                        ? { duration: 0 }
                        : MOTION_TRANSITIONS.springNav
                    }
                    aria-hidden="true"
                  />
                )}
                <span className="rail-item-icon">
                  <Icon size={17} strokeWidth={isActive ? 2.2 : 1.8} />
                </span>
                {isExpanded && (
                  <>
                    <span className="rail-item-label">{item.label}</span>
                    <span className="rail-item-shortcut" aria-hidden="true">
                      {isActive ? <ChevronRight size={13} /> : shortcut}
                    </span>
                  </>
                )}
              </button>
            );
          })}
        </nav>
      </LayoutGroup>

      <div className="nav-rail-footer">
        <span className="rail-shortcut-hint">
          {isExpanded ? "KEYS 1–6 · ESC INSPECTOR" : "1–6"}
        </span>
      </div>
    </aside>
  );
}
