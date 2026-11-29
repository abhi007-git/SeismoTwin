import { BrainCircuit } from "lucide-react";
import { PlaceholderView } from "../components/layout/PlaceholderView";

export function DamageIntelligence() {
  return (
    <PlaceholderView
      kicker="DIAGNOSTIC MODULE · MODEL ANALYSIS"
      title="Damage Intelligence"
      description="Inspect full 4×4 confusion matrices, regional error stratification, and spatial predictive uncertainty distributions for MLP and GCN out-of-fold predictions."
      plannedEndpoints={[
        "GET /api/v1/overview",
        "GET /api/v1/buildings",
        "GET /api/v1/buildings/{building_id}",
      ]}
      icon={BrainCircuit}
    />
  );
}
