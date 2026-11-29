import type { ReactNode } from "react";

interface CommandDockProps {
  children: ReactNode;
}

export function CommandDock({ children }: CommandDockProps) {
  return (
    <div className="command-dock-wrap">
      <div className="command-dock" role="toolbar" aria-label="Workspace commands">
        {children}
      </div>
    </div>
  );
}
