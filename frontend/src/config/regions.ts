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
    centroidLat: 36.207456,
    centroidLon: 36.154056,
    geojsonFeatureCount: 23167,
  },
  jindires: {
    region: "jindires",
    label: "Jindires",
    centroidLat: 36.394902,
    centroidLon: 36.688877,
    geojsonFeatureCount: 6081,
  },
  nurdagi: {
    region: "nurdagi",
    label: "Nurdagi",
    centroidLat: 37.180641,
    centroidLon: 36.740453,
    geojsonFeatureCount: 874,
  },
};
