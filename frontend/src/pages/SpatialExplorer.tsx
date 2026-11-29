import { Map as MapIcon } from "lucide-react";
import { PlaceholderView } from "../components/layout/PlaceholderView";

export function SpatialExplorer() {
  return (
    <PlaceholderView
      kicker="GEOSPATIAL MODULE · MAP VIEWPORT"
      title="Spatial Explorer"
      description="Explore verified building footprints, regional boundaries, and spatial graph attributes across Antakya, Jindires, and Nurdagi using MapLibre GL without synthetic coordinates or fabricated 3D extrusions."
      plannedEndpoints={[
        "GET /api/v1/regions/{region}/geojson",
        "GET /api/v1/buildings",
        "GET /api/v1/buildings/{building_id}",
      ]}
      icon={MapIcon}
    />
  );
}
