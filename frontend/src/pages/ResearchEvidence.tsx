import { FileText } from "lucide-react";
import { PlaceholderView } from "../components/layout/PlaceholderView";

export function ResearchEvidence() {
  return (
    <PlaceholderView
      kicker="RESEARCH ARCHIVE · PROVENANCE & VALIDATION"
      title="Research & Evidence"
      description="Review dataset lineage, unresolved label provenance notes, paired statistical hypothesis tests, and methodological boundaries in the scientific light workspace."
      plannedEndpoints={[
        "GET /api/v1/overview",
        "GET /api/v1/statistics/comparisons",
      ]}
      icon={FileText}
    />
  );
}
