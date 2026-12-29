import { useEffect, useRef } from "react";
import type { KeyboardEvent as ReactKeyboardEvent, ReactNode } from "react";
import {
  Activity,
  BookOpen,
  Compass,
  FlaskConical,
  Home,
  Layers,
  ListChecks,
  Menu,
  Monitor,
  Moon,
  RefreshCw,
  Search,
  Settings2,
  Sun,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { LayoutGroup, motion, useReducedMotion } from "motion/react";
import { ALL_NAV_ITEMS, PRIMARY_NAV, SYSTEM_NAV } from "../../config/navigation";
import type { PrimaryNavId } from "../../config/navigation";
import type { ThemePreference } from "../../config/themeTokens";
import { formatCount } from "../../services/dashboardApi";
import { SeismoTwinMark } from "../ui/SeismoTwinMark";
import { StatusPill } from "../ui/StatusPill";

const NAV_ICONS: Record<PrimaryNavId, LucideIcon> = {
  overview: Home,
  explore: Compass,
  assess: Layers,
  prioritise: ListChecks,
  simulate: FlaskConical,
  research: BookOpen,
  system: Settings2,
};

interface AppShellProps {
  activeNav: PrimaryNavId;
  onSelectNav: (navId: PrimaryNavId) => void;
  onOpenPublicHome: () => void;
  onOpenSearch: () => void;
  onOpenGuide?: () => void;
  themePreference: ThemePreference;
  onChangeThemePreference: (pref: ThemePreference) => void;
  mobileNavOpen: boolean;
  onOpenMobileNav: () => void;
  onCloseMobileNav: () => void;
  apiOnline: boolean;
  apiStatusCode: number | null;
  loading: boolean;
  onRefresh: () => void;
  buildingCount: number | null;
  wideContent?: boolean;
  children: ReactNode;
}

export function AppShell({
  activeNav,
  onSelectNav,
  onOpenPublicHome,
  onOpenSearch,
  onOpenGuide,
  themePreference,
  onChangeThemePreference,
  mobileNavOpen,
  onOpenMobileNav,
  onCloseMobileNav,
  apiOnline,
  apiStatusCode,
  loading,
  onRefresh,
  buildingCount,
  wideContent = false,
  children,
}: AppShellProps) {
  const shouldReduceMotion = useReducedMotion();
  const sidebarRef = useRef<HTMLElement | null>(null);
  const menuBtnRef = useRef<HTMLButtonElement | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevOpenRef = useRef(mobileNavOpen);

  useEffect(() => {
    const prev = prevOpenRef.current;
    prevOpenRef.current = mobileNavOpen;
    if (!prev && mobileNavOpen) {
      closeBtnRef.current?.focus();
    } else if (prev && !mobileNavOpen) {
      menuBtnRef.current?.focus();
    }
  }, [mobileNavOpen]);

  const handleDrawerKeyDown = (e: ReactKeyboardEvent<HTMLElement>) => {
    if (!mobileNavOpen) return;
    if (e.key === "Escape") {
      onCloseMobileNav();
      return;
    }
    if (e.key !== "Tab" || !sidebarRef.current) return;
    const focusables = Array.from(
      sidebarRef.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((el) => window.getComputedStyle(el).display !== "none");
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  const activeDef = ALL_NAV_ITEMS.find((i) => i.id === activeNav) ?? PRIMARY_NAV[0];

  const statusTone = loading
    ? "neutral"
    : apiOnline
      ? "ok"
      : apiStatusCode === 503
        ? "warn"
        : "error";
  const statusLabel = loading
    ? "Syncing…"
    : apiOnline
      ? buildingCount
        ? `Live · ${formatCount(buildingCount)} buildings`
        : "Backend live"
      : apiStatusCode === 503
        ? "503 Unconfigured"
        : "Offline";

  return (
    <div className="sx-shell">
      <a href="#main-content" className="sx-skip-link">
        Skip to main content
      </a>

      <aside
        ref={sidebarRef}
        id="primary-sidebar"
        className={`sx-sidebar ${mobileNavOpen ? "is-open" : ""}`}
        aria-label="Primary navigation"
        onKeyDown={handleDrawerKeyDown}
      >
        <div className="sx-sidebar-brand">
          <button
            type="button"
            className="sx-brand-link"
            onClick={onOpenPublicHome}
            title="Return to SeismoTwin public site"
          >
            <SeismoTwinMark size={22} />
            <span>SeismoTwin</span>
          </button>
          <button
            ref={closeBtnRef}
            type="button"
            className="sx-btn sx-btn-ghost sx-btn-icon sx-drawer-close-btn"
            onClick={onCloseMobileNav}
            aria-label="Close navigation menu"
          >
            <X size={16} />
          </button>
        </div>

        <LayoutGroup id="sx-primary-nav">
          <div className="sx-sidebar-section-label">Workspace</div>
          <nav className="sx-nav-list" aria-label="Primary workflows">
            {PRIMARY_NAV.map((item, idx) => {
              const Icon = NAV_ICONS[item.id];
              const isActive = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`sx-nav-item ${isActive ? "is-active" : ""}`}
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => {
                    onSelectNav(item.id);
                    onCloseMobileNav();
                  }}
                >
                  {isActive && (
                    <motion.span
                      layoutId="primary-nav-indicator"
                      className="sx-nav-active-bg"
                      transition={
                        shouldReduceMotion
                          ? { duration: 0 }
                          : { type: "spring", stiffness: 460, damping: 36 }
                      }
                      aria-hidden="true"
                    />
                  )}
                  <Icon size={16} strokeWidth={isActive ? 2.1 : 1.75} aria-hidden="true" />
                  <span>{item.label}</span>
                  <span className="sx-nav-item-hint sx-hide-sm" aria-hidden="true">
                    {idx + 1}
                  </span>
                </button>
              );
            })}
          </nav>
        </LayoutGroup>

        <div className="sx-sidebar-footer">
          <button
            type="button"
            className={`sx-nav-item ${activeNav === SYSTEM_NAV.id ? "is-active" : ""}`}
            aria-current={activeNav === SYSTEM_NAV.id ? "page" : undefined}
            onClick={() => {
              onSelectNav("system");
              onCloseMobileNav();
            }}
          >
            <Activity size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>{SYSTEM_NAV.label}</span>
          </button>
          <button
            type="button"
            className="sx-nav-item"
            onClick={() => {
              onOpenPublicHome();
              onCloseMobileNav();
            }}
          >
            <Compass size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>About &amp; Portal</span>
          </button>
        </div>
      </aside>

      {mobileNavOpen && (
        <button
          type="button"
          className="sx-scrim"
          aria-label="Close navigation overlay"
          onClick={onCloseMobileNav}
        />
      )}

      <div className="sx-main-column">
        <header className="sx-header">
          <div className="sx-header-left">
            <button
              ref={menuBtnRef}
              type="button"
              className="sx-btn sx-btn-ghost sx-btn-icon sx-mobile-menu-btn"
              onClick={onOpenMobileNav}
              aria-label="Open navigation menu"
              aria-expanded={mobileNavOpen}
              aria-controls="primary-sidebar"
            >
              <Menu size={18} />
            </button>
            <div className="sx-header-crumb">
              <span className="sx-hide-sm">SeismoTwin</span>
              <span className="sx-hide-sm" aria-hidden="true">/</span>
              <strong>{activeDef.label}</strong>
            </div>
          </div>

          <div className="sx-header-right">
            {onOpenGuide && (
              <button
                type="button"
                className="sx-btn sx-hide-sm"
                style={{ minHeight: 32, padding: "0 10px", fontSize: "0.8rem", color: "var(--st-text-muted)" }}
                onClick={onOpenGuide}
                title="Open guided walkthrough"
              >
                <Activity size={13} aria-hidden="true" />
                <span>Guide</span>
              </button>
            )}
            <button
              type="button"
              className="sx-btn sx-hide-sm"
              style={{ minHeight: 32, padding: "0 10px", fontSize: "0.8rem", color: "var(--st-text-muted)" }}
              onClick={onOpenSearch}
              title="Quick jump (Ctrl+K)"
            >
              <Search size={13} aria-hidden="true" />
              <span>Jump</span>
              <span className="sx-mono" style={{ fontSize: "0.7rem", opacity: 0.75 }}>⌘K</span>
            </button>

            <StatusPill tone={statusTone} label={statusLabel} />

            <button
              type="button"
              className="sx-btn sx-btn-ghost sx-btn-icon"
              onClick={onRefresh}
              disabled={loading}
              aria-label="Refresh backend data"
              title="Refresh backend data"
            >
              <RefreshCw size={15} className={loading ? "spin" : ""} />
            </button>

            <div className="sx-theme-group" role="group" aria-label="Color theme">
              {(
                [
                  { id: "light", label: "Light theme", icon: Sun },
                  { id: "dark", label: "Dark theme", icon: Moon },
                  { id: "system", label: "System theme", icon: Monitor },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  className={`sx-theme-btn ${themePreference === id ? "is-active" : ""}`}
                  onClick={() => onChangeThemePreference(id)}
                  aria-label={label}
                  aria-pressed={themePreference === id}
                  title={label}
                >
                  <Icon size={14} />
                </button>
              ))}
            </div>
          </div>
        </header>

        <main
          id="main-content"
          className={`sx-content ${wideContent ? "is-wide" : ""}`}
          tabIndex={-1}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
