import { Target } from "lucide-react";
import { PlaceholderView } from "../components/layout/PlaceholderView";

export function InspectionIntelligence() {
  return (
    <PlaceholderView
      kicker="DECISION SUPPORT · PRIORITISATION"
      title="Inspection Intelligence"
      description="Compare uncertainty sampling, spatial-degree heuristics, and value-of-information (VOI) inspection queues under global and region-stratified deployment budgets."
      plannedEndpoints={[
        "GET /api/v1/inspection/rankings",
        "GET /api/v1/buildings/{building_id}",
      ]}
      icon={Target}
    />
  );
}
