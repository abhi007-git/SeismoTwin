import { useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent, RefObject } from "react";
import {
  BrainCircuit,
  Building2,
  ChevronRight,
  ClipboardCheck,
  FileText,
  FlaskConical,
  Gauge,
  Map as MapIcon,
  PanelLeftClose,
  PanelLeftOpen,
  SlidersHorizontal,
  Waves,
  Waypoints,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { LayoutGroup, motion, useReducedMotion } from "motion/react";
import type { CanonicalObservatoryPageId, PageId } from "../../types/dashboard";
import { NAV_ITEMS } from "../../config/navigation";
import { normalizePageId } from "../../config/routes";
import { MOTION_TRANSITIONS } from "../../config/motion";

const NAV_ICONS: Record<CanonicalObservatoryPageId, LucideIcon> = {
  overview: Gauge,
  "spatial-explorer": MapIcon,
  buildings: Building2,
  "spatial-network": Waypoints,
  "damage-inspection": ClipboardCheck,
  "simulation-laboratory": FlaskConical,
  "model-intelligence": BrainCircuit,
  "research-evidence": FileText,
  "control-centre": SlidersHorizontal,
};

interface FloatingNavRailProps {
  activePage: PageId;
  onSelectPage: (page: PageId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  closeButtonRef?: RefObject<HTMLButtonElement | null>;
  isMobileViewport?: boolean;
}

function getFocusableDrawerElements(container: HTMLElement): HTMLElement[] {
  const candidates = container.querySelectorAll<HTMLElement>(
    'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
  );
  return Array.from(candidates).filter((el) => {
    if (el.classList.contains("rail-pin-button")) {
      return false;
    }
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden";
  });
}

export function FloatingNavRail({
  activePage,
  onSelectPage,
  mobileOpen,
  onCloseMobile,
  closeButtonRef,
  isMobileViewport = false,
}: FloatingNavRailProps) {
  const shouldReduceMotion = useReducedMotion();
  const [pinnedExpanded, setPinnedExpanded] = useState(false);
  const [hovered, setHovered] = useState(false);
  const asideRef = useRef<HTMLElement | null>(null);

  const isExpanded = pinnedExpanded || hovered || mobileOpen;
  const { pageId: canonicalActivePage } = normalizePageId(activePage);
  const isClosedMobileDrawer = isMobileViewport && !mobileOpen;

  const handleDrawerKeyDown = (event: ReactKeyboardEvent<HTMLElement>) => {
    if (!mobileOpen || event.key !== "Tab" || !asideRef.current) {
      return;
    }

    const focusables = getFocusableDrawerElements(asideRef.current);
    if (focusables.length === 0) return;

    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    const activeElement = document.activeElement;

    if (event.shiftKey) {
      if (activeElement === first || !asideRef.current.contains(activeElement)) {
        event.preventDefault();
        last.focus();
      }
    } else if (activeElement === last || !asideRef.current.contains(activeElement)) {
      event.preventDefault();
      first.focus();
    }
  };

  return (
    <aside
      ref={asideRef}
      id="observatory-nav-rail"
      className={`nav-rail ${isExpanded ? "nav-rail-expanded" : ""} ${
        mobileOpen ? "nav-rail-mobile-open" : ""
      }`}
      role={mobileOpen ? "dialog" : undefined}
      aria-modal={mobileOpen ? true : undefined}
      aria-hidden={isClosedMobileDrawer ? true : undefined}
      inert={isClosedMobileDrawer}
      aria-label="Primary observatory navigation"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      onKeyDown={handleDrawerKeyDown}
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
          ref={closeButtonRef}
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
            const isActive = canonicalActivePage === item.id;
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
          {isExpanded ? "KEYS 1–9 · ⌘K JUMP" : "1–9"}
        </span>
      </div>
    </aside>
  );
}
