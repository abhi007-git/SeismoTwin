import { useRef } from "react";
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
  apiError,
  lastUpdated,
  buildingCount,
  inspectorTarget,
  onCloseInspector,
  dockContent,
  children,
}: ObservatoryShellProps) {
  const workspaceBoundsRef = useRef<HTMLDivElement | null>(null);
  const inspectorOpen = inspectorTarget !== null;

  return (
    <div className={`observatory-shell theme-${theme}`}>
      {/* Honest spatial coordinate-grid observatory backdrop (Stage 1) */}
      <div className="observatory-coordinate-backdrop" aria-hidden="true">
        <div className="coordinate-graticule" />
        <div className="coordinate-axis-meta">
          <span>STAGE: COORDINATE OBSERVATORY</span>
          <span>BOUNDING SECTOR: 36.18°N–37.19°N · 36.12°E–36.75°E</span>
        </div>
      </div>

      <TopUtilityBar
        currentPage={currentPageConfig}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onOpenMobileNav={onOpenMobileNav}
        onRefresh={onRefresh}
        onResetLayout={onResetLayout}
        showResetLayout={activePage === "overview"}
        isLayoutModified={isLayoutModified}
        loading={loading}
        apiOnline={apiOnline}
        apiError={apiError}
        lastUpdated={lastUpdated}
        buildingCount={buildingCount}
      />

      <FloatingNavRail
        activePage={activePage}
        onSelectPage={onSelectPage}
        mobileOpen={mobileNavOpen}
        onCloseMobile={onCloseMobileNav}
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
