export interface RegionCoordinateMeta {
  region: "antakya" | "jindires" | "nurdagi";
  label: string;
  centroidLat: number;
  centroidLon: number;
  geojsonFeatureCount: number;
}

export const VERIFIED_REGIONS: Record<string, RegionCoordinateMeta> = {
  antakya: {
    region: "antakya",
    label: "Antakya",
    centroidLat: 36.207457,
    centroidLon: 36.15407,
    geojsonFeatureCount: 23167,
  },
  jindires: {
    region: "jindires",
    label: "Jindires",
    centroidLat: 36.394899,
    centroidLon: 36.688887,
    geojsonFeatureCount: 6081,
  },
  nurdagi: {
    region: "nurdagi",
    label: "Nurdagi",
    centroidLat: 37.180641,
    centroidLon: 36.74047,
    geojsonFeatureCount: 874,
  },
};
