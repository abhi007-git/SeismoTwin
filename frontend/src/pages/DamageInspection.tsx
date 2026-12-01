import { BrainCircuit, Target } from "lucide-react";
import type { DamageInspectionTab } from "../types/dashboard";
import { DamageIntelligence } from "./DamageIntelligence";
import { InspectionIntelligence } from "./InspectionIntelligence";

interface DamageInspectionProps {
  activeTab: DamageInspectionTab;
  onSelectTab: (tab: DamageInspectionTab) => void;
}

export function DamageInspection({
  activeTab,
  onSelectTab,
}: DamageInspectionProps) {
  return (
    <div className="damage-inspection-module">
      <div className="placeholder-panel">
        <div className="panel-kicker">
          UNIFIED DIAGNOSTIC &amp; PRIORITISATION MODULE
        </div>
        <div
          className="dock-group"
          role="tablist"
          aria-label="Damage and Inspection Intelligence sections"
        >
          <button
            id="tab-damage-intelligence"
            type="button"
            role="tab"
            aria-selected={activeTab === "damage"}
            aria-controls="panel-damage-intelligence"
            className={`dock-btn ${activeTab === "damage" ? "active" : ""}`}
            onClick={() => onSelectTab("damage")}
          >
            <BrainCircuit size={14} aria-hidden="true" />
            <span>Damage Intelligence</span>
          </button>

          <button
            id="tab-inspection-intelligence"
            type="button"
            role="tab"
            aria-selected={activeTab === "inspection"}
            aria-controls="panel-inspection-intelligence"
            className={`dock-btn ${activeTab === "inspection" ? "active" : ""}`}
            onClick={() => onSelectTab("inspection")}
          >
            <Target size={14} aria-hidden="true" />
            <span>Inspection Intelligence</span>
          </button>
        </div>
      </div>

      {activeTab === "damage" ? (
        <div
          id="panel-damage-intelligence"
          role="tabpanel"
          aria-labelledby="tab-damage-intelligence"
        >
          <DamageIntelligence />
        </div>
      ) : (
        <div
          id="panel-inspection-intelligence"
          role="tabpanel"
          aria-labelledby="tab-inspection-intelligence"
        >
          <InspectionIntelligence />
        </div>
      )}
    </div>
  );
}
