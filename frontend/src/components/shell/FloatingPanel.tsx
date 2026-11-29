import { useCallback, useEffect, useRef } from "react";
import type { ReactNode, RefObject } from "react";
import { GripHorizontal, Maximize2, Minimize2 } from "lucide-react";
import {
  animate,
  motion,
  useDragControls,
  useMotionValue,
  useReducedMotion,
} from "motion/react";
import type { FloatingPanelState, PanelSnapSlot } from "../../types/dashboard";
import { MOTION_EASE } from "../../config/motion";

interface FloatingPanelProps {
  id: string;
  kicker?: string;
  title: string;
  badge?: string;
  state: FloatingPanelState;
  boundsRef: RefObject<HTMLDivElement | null>;
  isFocused: boolean;
  onFocus: () => void;
  onDragEndPosition: (x: number, y: number) => void;
  onSnapChange: (snap: PanelSnapSlot) => void;
  onToggleMinimize: () => void;
  variant?: "standard" | "wide" | "compact";
  children: ReactNode;
}

const SNAP_CORNERS: { slot: PanelSnapSlot; label: string; short: string }[] = [
  { slot: "top-left", label: "Snap panel to top left", short: "TL" },
  { slot: "top-right", label: "Snap panel to top right", short: "TR" },
  { slot: "bottom-left", label: "Snap panel to bottom left", short: "BL" },
  { slot: "bottom-right", label: "Snap panel to bottom right", short: "BR" },
];

export function FloatingPanel({
  id,
  kicker,
  title,
  badge,
  state,
  boundsRef,
  isFocused,
  onFocus,
  onDragEndPosition,
  onSnapChange,
  onToggleMinimize,
  variant = "standard",
  children,
}: FloatingPanelProps) {
  const shouldReduceMotion = useReducedMotion();
  const dragControls = useDragControls();
  const panelRef = useRef<HTMLElement | null>(null);

  const x = useMotionValue(state.x);
  const y = useMotionValue(state.y);

  const clampIntoBounds = useCallback(() => {
    const panelEl = panelRef.current;
    const boundsEl = boundsRef.current;
    if (!panelEl || !boundsEl) return;

    // On narrow viewports, panels flow statically rather than floating
    if (window.innerWidth < 1100) {
      x.set(0);
      y.set(0);
      return;
    }

    const panelRect = panelEl.getBoundingClientRect();
    const boundsRect = boundsEl.getBoundingClientRect();
    let dx = 0;
    let dy = 0;

    if (panelRect.right > boundsRect.right) {
      dx = boundsRect.right - panelRect.right;
    } else if (panelRect.left < boundsRect.left) {
      dx = boundsRect.left - panelRect.left;
    }

    if (panelRect.bottom > boundsRect.bottom) {
      dy = boundsRect.bottom - panelRect.bottom;
    } else if (panelRect.top < boundsRect.top) {
      dy = boundsRect.top - panelRect.top;
    }

    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) {
      const nextX = x.get() + dx;
      const nextY = y.get() + dy;
      x.set(nextX);
      y.set(nextY);
      onDragEndPosition(nextX, nextY);
    }
  }, [boundsRef, onDragEndPosition, x, y]);

  useEffect(() => {
    if (shouldReduceMotion) {
      x.set(state.x);
      y.set(state.y);
      return;
    }
    const cx = animate(x, state.x, { duration: 0.28, ease: MOTION_EASE });
    const cy = animate(y, state.y, { duration: 0.28, ease: MOTION_EASE });
    return () => {
      cx.stop();
      cy.stop();
    };
  }, [state.x, state.y, state.snap, shouldReduceMotion, x, y]);

  useEffect(() => {
    const boundsEl = boundsRef.current;
    if (!boundsEl) return;

    const observer = new ResizeObserver(() => {
      clampIntoBounds();
    });
    observer.observe(boundsEl);
    return () => observer.disconnect();
  }, [boundsRef, clampIntoBounds, state.minimized, state.snap]);

  return (
    <motion.section
      ref={panelRef}
      data-panel-id={id}
      className={`floating-panel snap-${state.snap} variant-${variant} ${
        state.minimized ? "is-minimized" : ""
      } ${isFocused ? "is-focused" : ""}`}
      style={{ x, y }}
      drag
      dragControls={dragControls}
      dragListener={false}
      dragConstraints={boundsRef}
      dragElastic={0.03}
      dragMomentum={false}
      onPointerDown={onFocus}
      onDragEnd={() => {
        onDragEndPosition(Math.round(x.get()), Math.round(y.get()));
        requestAnimationFrame(clampIntoBounds);
      }}
      aria-label={title}
    >
      <header className="floating-panel-header">
        <div
          className="floating-panel-drag-handle"
          onPointerDown={(event) => {
            if (window.innerWidth >= 1100) {
              dragControls.start(event);
            }
          }}
          title="Drag panel"
        >
          <GripHorizontal
            size={14}
            className="drag-grip-icon"
            aria-hidden="true"
          />
          <div className="floating-panel-titles">
            {kicker && <span className="floating-panel-kicker">{kicker}</span>}
            <div className="floating-panel-title-row">
              <h2>{title}</h2>
              {badge && <span className="floating-panel-badge">{badge}</span>}
            </div>
          </div>
        </div>

        <div className="floating-panel-controls">
          <div
            className="snap-cluster"
            role="group"
            aria-label={`Snap position for ${title}`}
          >
            {SNAP_CORNERS.map((corner) => {
              const active = state.snap === corner.slot && state.x === 0 && state.y === 0;
              return (
                <button
                  key={corner.slot}
                  type="button"
                  className={`snap-btn ${active ? "active" : ""}`}
                  onClick={() => onSnapChange(corner.slot)}
                  aria-label={corner.label}
                  aria-pressed={active}
                  title={corner.label}
                >
                  {corner.short}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            className="panel-control-btn"
            onClick={onToggleMinimize}
            aria-label={
              state.minimized ? `Restore ${title}` : `Minimize ${title}`
            }
            aria-expanded={!state.minimized}
            title={state.minimized ? "Restore panel" : "Minimize panel"}
          >
            {state.minimized ? <Maximize2 size={13} /> : <Minimize2 size={13} />}
          </button>
        </div>
      </header>

      {!state.minimized && (
        <div className="floating-panel-body">{children}</div>
      )}
    </motion.section>
  );
}
