import type { LucideIcon } from "lucide-react";
import { Clock } from "lucide-react";
import { RevealSection } from "../motion/RevealSection";

interface PlaceholderViewProps {
  kicker: string;
  title: string;
  description: string;
  plannedEndpoints: string[];
  icon: LucideIcon;
}

export function PlaceholderView({
  kicker,
  title,
  description,
  plannedEndpoints,
  icon: Icon,
}: PlaceholderViewProps) {
  return (
    <RevealSection delay={0.04}>
      <section className="placeholder-panel">
        <div className="placeholder-top">
          <div className="placeholder-icon" aria-hidden="true">
            <Icon size={24} strokeWidth={1.8} />
          </div>
          <div>
            <div className="panel-kicker">{kicker}</div>
            <h1>{title}</h1>
          </div>
        </div>

        <p className="placeholder-description">{description}</p>

        <div className="placeholder-meta">
          <div className="placeholder-status-pill">
            <Clock size={13} aria-hidden="true" />
            <span>IMPLEMENTATION IN PROGRESS · NO SYNTHETIC DATA SHOWN</span>
          </div>

          <div className="placeholder-endpoints">
            <span>RESERVED BACKEND INTEGRATIONS</span>
            <div className="endpoint-chips">
              {plannedEndpoints.map((endpoint) => (
                <code key={endpoint}>{endpoint}</code>
              ))}
            </div>
          </div>
        </div>
      </section>
    </RevealSection>
  );
}
