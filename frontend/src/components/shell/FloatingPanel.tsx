import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode, RefObject, KeyboardEvent } from "react";
import { GripHorizontal, Maximize2, Minimize2 } from "lucide-react";
import {
  animate,
  motion,
  useDragControls,
  useMotionValue,
  useReducedMotion,
} from "motion/react";
import type {
  FloatingPanelState,
  OverviewPanelId,
  PanelSnapSlot,
} from "../../types/dashboard";
import { MOTION_EASE } from "../../config/motion";

interface FloatingPanelProps {
  id: OverviewPanelId;
  kicker?: string;
  title: string;
  badge?: string;
  state: FloatingPanelState;
  boundsRef: RefObject<HTMLDivElement | null>;
  focusOrder: OverviewPanelId[];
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
  focusOrder,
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
  const [announcement, setAnnouncement] = useState("");

  const x = useMotionValue(state.x);
  const y = useMotionValue(state.y);

  // Authoritative z-index derived from focusOrder index (no independent z-index persisted)
  const focusIndex = focusOrder.indexOf(id);
  const zIndex = 15 + (focusIndex !== -1 ? focusIndex : 0);
  const isFocused = focusOrder[focusOrder.length - 1] === id;

  const clampIntoBounds = useCallback(() => {
    const panelEl = panelRef.current;
    const boundsEl = boundsRef.current;
    if (!panelEl || !boundsEl) return;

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
      onDragEndPosition(Math.round(nextX), Math.round(nextY));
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

  const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const step = event.shiftKey ? 8 : 20;
    let nextX = x.get();
    let nextY = y.get();
    let handled = false;

    if (event.key === "ArrowLeft") {
      nextX -= step;
      handled = true;
    } else if (event.key === "ArrowRight") {
      nextX += step;
      handled = true;
    } else if (event.key === "ArrowUp") {
      nextY -= step;
      handled = true;
    } else if (event.key === "ArrowDown") {
      nextY += step;
      handled = true;
    }

    if (handled) {
      event.preventDefault();
      x.set(nextX);
      y.set(nextY);
      onFocus();
      onDragEndPosition(Math.round(nextX), Math.round(nextY));
      setAnnouncement(`Moved ${title} to position X ${Math.round(nextX)}, Y ${Math.round(nextY)}`);
    }
  };

  return (
    <motion.section
      ref={panelRef}
      data-panel-id={id}
      className={`floating-panel snap-${state.snap} variant-${variant} ${
        state.minimized ? "is-minimized" : ""
      } ${isFocused ? "is-focused" : ""}`}
      style={{ x, y, zIndex }}
      drag
      dragControls={dragControls}
      dragListener={false}
      dragConstraints={boundsRef}
      dragElastic={0.03}
      dragMomentum={false}
      onPointerDown={onFocus}
      onFocus={onFocus}
      tabIndex={0}
      onKeyDown={handleKeyDown}
      onDragEnd={() => {
        const finalX = Math.round(x.get());
        const finalY = Math.round(y.get());
        onDragEndPosition(finalX, finalY);
        setAnnouncement(`Dragged ${title} to position X ${finalX}, Y ${finalY}`);
        requestAnimationFrame(clampIntoBounds);
      }}
      aria-label={title}
    >
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {announcement}
      </div>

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
              const active =
                state.snap === corner.slot && state.x === 0 && state.y === 0;
              return (
                <button
                  key={corner.slot}
                  type="button"
                  className={`snap-btn ${active ? "active" : ""}`}
                  onClick={() => {
                    onSnapChange(corner.slot);
                    setAnnouncement(`Snapped ${title} to ${corner.slot}`);
                  }}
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
            onClick={() => {
              onToggleMinimize();
              setAnnouncement(
                state.minimized
                  ? `Restored ${title}`
                  : `Minimized ${title}`,
              );
            }}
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
