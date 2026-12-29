import { useEffect, useRef, useState } from "react";
import type { ReactNode, RefObject } from "react";
import type {
  InspectorTarget,
  NavItemConfig,
  PageId,
  ThemeMode,
} from "../../types/dashboard";
import { FloatingNavRail } from "./FloatingNavRail";
import { TopUtilityBar } from "./TopUtilityBar";
import { CommandDock } from "./CommandDock";
import { ContextualInspector } from "./ContextualInspector";

const MOBILE_MEDIA_QUERY = "(max-width: 900px)";

function getInitialMobileViewport(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia(MOBILE_MEDIA_QUERY).matches;
}

interface ObservatoryShellProps {
  activePage: PageId;
  currentPageConfig: NavItemConfig;
  onSelectPage: (page: PageId) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  mobileNavOpen: boolean;
  onOpenMobileNav: () => void;
  onCloseMobileNav: () => void;
  onRefresh: () => void;
  onResetLayout: () => void;
  isLayoutModified: boolean;
  loading: boolean;
  apiOnline: boolean;
  apiStatusCode?: number | null;
  apiError: string;
  lastUpdated: string;
  buildingCount: number | null;
  inspectorTarget: InspectorTarget | null;
  onCloseInspector: () => void;
  dockContent?: ReactNode;
  children: (boundsRef: RefObject<HTMLDivElement | null>) => ReactNode;
}

export function ObservatoryShell({
  activePage,
  currentPageConfig,
  onSelectPage,
  theme,
  onToggleTheme,
  mobileNavOpen,
  onOpenMobileNav,
  onCloseMobileNav,
  onRefresh,
  onResetLayout,
  isLayoutModified,
  loading,
  apiOnline,
  apiStatusCode = null,
  apiError,
  lastUpdated,
  buildingCount,
  inspectorTarget,
  onCloseInspector,
  dockContent,
  children,
}: ObservatoryShellProps) {
  const workspaceBoundsRef = useRef<HTMLDivElement | null>(null);
  const mobileMenuButtonRef = useRef<HTMLButtonElement | null>(null);
  const drawerCloseButtonRef = useRef<HTMLButtonElement | null>(null);
  const prevMobileNavOpenRef = useRef(mobileNavOpen);
  const onCloseMobileNavRef = useRef(onCloseMobileNav);
  const [isMobileViewport, setIsMobileViewport] = useState<boolean>(
    getInitialMobileViewport,
  );
  const inspectorOpen = inspectorTarget !== null;

  useEffect(() => {
    onCloseMobileNavRef.current = onCloseMobileNav;
  }, [onCloseMobileNav]);

  useEffect(() => {
    if (
      typeof window === "undefined" ||
      typeof window.matchMedia !== "function"
    ) {
      return;
    }

    const mediaQuery = window.matchMedia(MOBILE_MEDIA_QUERY);
    const handleChange = (event: MediaQueryListEvent) => {
      setIsMobileViewport(event.matches);
      if (!event.matches) {
        onCloseMobileNavRef.current();
      }
    };

    mediaQuery.addEventListener("change", handleChange);
    return () => mediaQuery.removeEventListener("change", handleChange);
  }, []);

  useEffect(() => {
    const prevOpen = prevMobileNavOpenRef.current;
    prevMobileNavOpenRef.current = mobileNavOpen;

    if (!prevOpen && mobileNavOpen) {
      drawerCloseButtonRef.current?.focus();
    } else if (prevOpen && !mobileNavOpen && isMobileViewport) {
      const trigger = mobileMenuButtonRef.current;
      if (trigger && window.getComputedStyle(trigger).display !== "none") {
        trigger.focus();
      }
    }
  }, [mobileNavOpen, isMobileViewport]);

  return (
    <div className={`observatory-shell theme-${theme}`}>
      {/* Honest spatial coordinate-grid observatory backdrop (Stage 1) */}
      <div className="observatory-coordinate-backdrop" aria-hidden="true">
        <div className="coordinate-graticule" />
        <div className="coordinate-axis-meta">
          <span>STAGE: COORDINATE OBSERVATORY</span>
          <span>STUDY REGIONS: ANTAKYA · JINDIRES · NURDAGI</span>
        </div>
      </div>

      <TopUtilityBar
        currentPage={currentPageConfig}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onOpenMobileNav={onOpenMobileNav}
        mobileNavOpen={mobileNavOpen}
        mobileMenuButtonRef={mobileMenuButtonRef}
        onRefresh={onRefresh}
        onResetLayout={onResetLayout}
        showResetLayout={activePage === "overview"}
        isLayoutModified={isLayoutModified}
        loading={loading}
        apiOnline={apiOnline}
        apiStatusCode={apiStatusCode}
        apiError={apiError}
        lastUpdated={lastUpdated}
        buildingCount={buildingCount}
      />

      <FloatingNavRail
        activePage={activePage}
        onSelectPage={onSelectPage}
        mobileOpen={mobileNavOpen}
        onCloseMobile={onCloseMobileNav}
        closeButtonRef={drawerCloseButtonRef}
        isMobileViewport={isMobileViewport}
      />

      {mobileNavOpen && (
        <button
          type="button"
          className="mobile-scrim"
          onClick={onCloseMobileNav}
          aria-label="Close navigation overlay"
        />
      )}

      <main
        ref={workspaceBoundsRef}
        className={`observatory-workspace-bounds ${
          inspectorOpen ? "with-inspector" : ""
        }`}
      >
        {children(workspaceBoundsRef)}
      </main>

      {dockContent && <CommandDock>{dockContent}</CommandDock>}

      <ContextualInspector
        target={inspectorTarget}
        onClose={onCloseInspector}
      />
    </div>
  );
}
