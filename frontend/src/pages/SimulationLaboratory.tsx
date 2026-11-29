import { Network } from "lucide-react";
import { PlaceholderView } from "../components/layout/PlaceholderView";

export function SimulationLaboratory() {
  return (
    <PlaceholderView
      kicker="DECISION SUPPORT · SCENARIO ARCHIVE"
      title="Simulation Laboratory"
      description="Explore recorded spatial disruption, repeated-transmission sensitivity, and containment experiment outputs across horizon-corrected benchmark runs."
      plannedEndpoints={[
        "GET /api/v1/simulations/overall",
        "GET /api/v1/simulations/best-policy",
        "GET /api/v1/simulations/scenarios",
      ]}
      icon={Network}
    />
  );
}
