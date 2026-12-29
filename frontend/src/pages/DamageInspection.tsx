import { BrainCircuit, Target } from "lucide-react";
import type {
  BuildingRecord,
  DamageInspectionTab,
  DashboardData,
  PageId,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { DamageIntelligence } from "./DamageIntelligence";
import { InspectionIntelligence } from "./InspectionIntelligence";

export interface DamageInspectionProps {
  activeTab: DamageInspectionTab;
  onSelectTab: (tab: DamageInspectionTab) => void;
  theme?: ThemeMode;
  data?: DashboardData | null;
  selectedRegion?: StudyRegionFilter;
  onChangeRegion?: (region: StudyRegionFilter) => void;
  onSelectBuilding?: (id: string, record: BuildingRecord | null) => void;
  onNavigatePage?: (page: PageId) => void;
  apiOnline?: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

export function DamageInspection({
  activeTab,
  onSelectTab,
  theme = "dark",
  data = null,
  selectedRegion = "all",
  onChangeRegion,
  onSelectBuilding,
  onNavigatePage,
  apiOnline = false,
  apiStatusCode = null,
  apiError = "",
  onRetry,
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
          <DamageIntelligence
            theme={theme}
            data={data}
            apiOnline={apiOnline}
            apiStatusCode={apiStatusCode}
            apiError={apiError}
            onRetry={onRetry}
          />
        </div>
      ) : (
        <div
          id="panel-inspection-intelligence"
          role="tabpanel"
          aria-labelledby="tab-inspection-intelligence"
        >
          <InspectionIntelligence
            theme={theme}
            selectedRegion={selectedRegion}
            onChangeRegion={onChangeRegion}
            onSelectBuilding={onSelectBuilding}
            onNavigatePage={onNavigatePage}
            apiOnline={apiOnline}
            apiStatusCode={apiStatusCode}
            apiError={apiError}
            onRetry={onRetry}
          />
        </div>
      )}
    </div>
  );
}
export default DamageInspection;
