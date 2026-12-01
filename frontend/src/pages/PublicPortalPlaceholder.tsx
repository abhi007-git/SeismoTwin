import { ArrowRight, Clock, Compass, Waves } from "lucide-react";
import { NAV_ITEMS, PUBLIC_NAV_ITEMS } from "../config/navigation";
import { OBSERVATORY_ROUTE_PATHS } from "../config/routes";
import type { PublicRouteId } from "../types/dashboard";

interface PublicPortalPlaceholderProps {
  routeId: PublicRouteId;
  onNavigatePath: (path: string) => void;
}

export function PublicPortalPlaceholder({
  routeId,
  onNavigatePath,
}: PublicPortalPlaceholderProps) {
  const activeSection =
    PUBLIC_NAV_ITEMS.find((item) => item.id === routeId) ?? PUBLIC_NAV_ITEMS[0];

  return (
    <div className="observatory-shell theme-dark">
      <div className="observatory-coordinate-backdrop" aria-hidden="true">
        <div className="coordinate-graticule" />
        <div className="coordinate-axis-meta">
          <span>STAGE 1A FOUNDATION · PUBLIC PORTAL PLACEHOLDER</span>
          <span>BOUNDING SECTOR: 36.18°N–37.19°N · 36.12°E–36.75°E</span>
        </div>
      </div>

      <header className="utility-bar">
        <div className="utility-capsule utility-left">
          <button
            type="button"
            className="utility-text-btn"
            onClick={() => onNavigatePath("/")}
            aria-label="SeismoTwin Public Portal Home"
          >
            <Waves size={15} className="utility-brand-icon" aria-hidden="true" />
            <span className="utility-brand-name">SEISMOTWIN</span>
          </button>

          <span className="utility-divider" aria-hidden="true" />

          <nav className="dock-group" aria-label="Public portal sections">
            {PUBLIC_NAV_ITEMS.map((item) => {
              const isActive = item.id === activeSection.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`dock-btn ${isActive ? "active" : ""}`}
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => onNavigatePath(item.path)}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="utility-capsule utility-right">
          <button
            type="button"
            className="dock-btn active"
            onClick={() => onNavigatePath("/app/overview")}
          >
            <span>Open Observatory</span>
            <ArrowRight size={13} aria-hidden="true" />
          </button>
        </div>
      </header>

      <main className="observatory-workspace-bounds">
        <section className="placeholder-panel" aria-labelledby="public-portal-title">
          <div className="placeholder-top">
            <div className="placeholder-icon" aria-hidden="true">
              <Compass size={24} strokeWidth={1.8} />
            </div>
            <div>
              <div className="panel-kicker">{activeSection.kicker}</div>
              <h1 id="public-portal-title">{activeSection.label}</h1>
            </div>
          </div>

          <p className="placeholder-description">
            {activeSection.description}
          </p>

          <div className="placeholder-meta">
            <div className="placeholder-status-pill">
              <Clock size={13} aria-hidden="true" />
              <span>
                STAGE 6 PUBLIC PORTAL PLACEHOLDER · ROUTE {activeSection.path}
              </span>
            </div>

            <div className="placeholder-endpoints">
              <span>OBSERVATORY MODULES</span>
              <div className="endpoint-chips">
                {NAV_ITEMS.map((item) => {
                  const targetPath = OBSERVATORY_ROUTE_PATHS[item.id];
                  return (
                    <button
                      key={item.id}
                      type="button"
                      className="dock-btn"
                      onClick={() => onNavigatePath(targetPath)}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
