import { useEffect, useMemo, useRef, useState } from "react";
import { CornerDownLeft, Search, X } from "lucide-react";

export interface CommandItem {
  id: string;
  label: string;
  group: string;
  hint?: string;
  onSelect: () => void;
}

interface CommandPaletteProps {
  open: boolean;
  items: CommandItem[];
  onClose: () => void;
}

export function CommandPalette({ open, items, onClose }: CommandPaletteProps) {
  if (!open) return null;
  return <CommandPaletteDialog items={items} onClose={onClose} />;
}

function CommandPaletteDialog({
  items,
  onClose,
}: Omit<CommandPaletteProps, "open">) {
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const id = window.setTimeout(() => inputRef.current?.focus(), 0);
    return () => window.clearTimeout(id);
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (item) =>
        item.label.toLowerCase().includes(q) ||
        item.group.toLowerCase().includes(q) ||
        (item.hint ?? "").toLowerCase().includes(q),
    );
  }, [items, query]);

  const safeIndex =
    filtered.length === 0 ? 0 : Math.min(activeIndex, filtered.length - 1);

  return (
    <div
      className="st-palette-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="st-palette-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Quick navigation and actions"
      >
        <div className="st-palette-input-row">
          <Search size={16} aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActiveIndex(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActiveIndex((prev) =>
                  filtered.length ? (prev + 1) % filtered.length : 0,
                );
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActiveIndex((prev) =>
                  filtered.length
                    ? (prev - 1 + filtered.length) % filtered.length
                    : 0,
                );
              } else if (e.key === "Enter" && filtered[safeIndex]) {
                e.preventDefault();
                filtered[safeIndex].onSelect();
                onClose();
              } else if (e.key === "Escape") {
                e.preventDefault();
                onClose();
              }
            }}
            placeholder="Jump to module, study region, or action…"
            aria-label="Search commands"
          />
          <button
            type="button"
            className="st-btn-ghost"
            style={{ minHeight: 28, padding: "0 8px" }}
            onClick={onClose}
            aria-label="Close command palette"
          >
            <X size={14} />
          </button>
        </div>

        <div className="st-palette-list" role="listbox" aria-label="Commands">
          {filtered.length === 0 ? (
            <div style={{ padding: 20, textAlign: "center", fontSize: "0.85rem", opacity: 0.7 }}>
              No matching commands found.
            </div>
          ) : (
            filtered.map((item, idx) => (
              <button
                key={item.id}
                type="button"
                role="option"
                aria-selected={idx === safeIndex}
                className={`st-palette-item ${idx === safeIndex ? "selected" : ""}`}
                onMouseEnter={() => setActiveIndex(idx)}
                onClick={() => {
                  item.onSelect();
                  onClose();
                }}
              >
                <span>
                  {item.label}{" "}
                  <small style={{ marginLeft: 8 }}>{item.group}</small>
                </span>
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  {item.hint && <small>{item.hint}</small>}
                  <CornerDownLeft size={12} aria-hidden="true" />
                </span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
