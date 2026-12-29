import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import "maplibre-gl/dist/maplibre-gl.css";
import { Map as MapLibreMap, NavigationControl, setWorkerUrl } from "maplibre-gl";
import type { GeoJSONSource, StyleSpecification } from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import {
  Building2,
  Compass,
  Download,
  Layers,
  Map as MapIcon,
  RefreshCw,
  Search,
  ShieldAlert,
} from "lucide-react";
import { VERIFIED_REGIONS } from "../config/regions";
import {
  DashboardApiError,
  fetchBuildingDetail,
  fetchRegionGeoJson,
  formatCount,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  DashboardData,
  GeoJsonFeatureProperties,
  PageId,
  RegionGeoJsonCollection,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { exportGeoJsonFile } from "../utils/exports";

setWorkerUrl(maplibreWorkerUrl);

type RegionFilter = StudyRegionFilter;

export interface SpatialExplorerProps {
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

const SECTOR_CENTER: [number, number] = [36.5, 36.68];

function buildGraticuleGeoJson() {
  const features: {
    type: "Feature";
    geometry: { type: "LineString"; coordinates: [number, number][] };
    properties: Record<string, never>;
  }[] = [];

  for (let lon = 35.5; lon <= 37.5; lon += 0.25) {
    features.push({
      type: "Feature",
      geometry: {
        type: "LineString",
        coordinates: [
          [lon, 35.5],
          [lon, 37.8],
        ],
      },
      properties: {},
    });
  }
  for (let lat = 35.5; lat <= 37.8; lat += 0.25) {
    features.push({
      type: "Feature",
      geometry: {
        type: "LineString",
        coordinates: [
          [35.5, lat],
          [37.5, lat],
        ],
      },
      properties: {},
    });
  }
  return { type: "FeatureCollection" as const, features };
}

function buildCentroidsGeoJson() {
  return {
    type: "FeatureCollection" as const,
    features: Object.values(VERIFIED_REGIONS).map((meta) => ({
      type: "Feature" as const,
      geometry: {
        type: "Point" as const,
        coordinates: [meta.centroidLon, meta.centroidLat],
      },
      properties: {
        region: meta.region,
        label: meta.label,
        geojsonFeatureCount: meta.geojsonFeatureCount,
      },
    })),
  };
}

function hasWebGLContext(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

function createMapStyle(theme: ThemeMode): StyleSpecification {
  const isDark = theme === "dark";
  return {
    version: 8,
    name: "SeismoTwin-Reference",
    sources: {
      "graticule-src": {
        type: "geojson",
        data: buildGraticuleGeoJson(),
      },
      "centroids-src": {
        type: "geojson",
        data: buildCentroidsGeoJson(),
      },
      "live-buildings-src": {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      },
    },
    layers: [
      {
        id: "bg",
        type: "background",
        paint: {
          "background-color": isDark ? "#06111f" : "#eaf0f6",
        },
      },
      {
        id: "graticule-lines",
        type: "line",
        source: "graticule-src",
        paint: {
          "line-color": isDark
            ? "rgba(56, 189, 248, 0.22)"
            : "rgba(18, 38, 58, 0.18)",
          "line-width": 1.1,
        },
      },
      {
        id: "live-buildings-fill",
        type: "fill",
        source: "live-buildings-src",
        filter: ["==", ["geometry-type"], "Polygon"],
        paint: {
          "fill-color": [
            "match",
            ["coalesce", ["get", "damage_lev"], ["get", "damage_class"], 0],
            1,
            isDark ? "#22d3ee" : "#0891b2",
            2,
            isDark ? "#f59e0b" : "#d97706",
            3,
            isDark ? "#fb923c" : "#ea580c",
            4,
            isDark ? "#f43f5e" : "#e11d48",
            isDark ? "#38bdf8" : "#0284c7",
          ],
          "fill-opacity": 0.65,
        },
      },
      {
        id: "live-buildings-points",
        type: "circle",
        source: "live-buildings-src",
        filter: ["==", ["geometry-type"], "Point"],
        paint: {
          "circle-radius": 4,
          "circle-color": [
            "match",
            ["coalesce", ["get", "damage_lev"], ["get", "damage_class"], 0],
            1,
            isDark ? "#22d3ee" : "#0891b2",
            2,
            isDark ? "#f59e0b" : "#d97706",
            3,
            isDark ? "#fb923c" : "#ea580c",
            4,
            isDark ? "#f43f5e" : "#e11d48",
            isDark ? "#38bdf8" : "#0284c7",
          ],
          "circle-stroke-width": 0.8,
          "circle-stroke-color": isDark ? "#040913" : "#ffffff",
        },
      },
      {
        id: "centroids-ring",
        type: "circle",
        source: "centroids-src",
        paint: {
          "circle-radius": 18,
          "circle-color": isDark
            ? "rgba(34, 211, 238, 0.16)"
            : "rgba(8, 145, 178, 0.14)",
          "circle-stroke-width": 1.4,
          "circle-stroke-color": isDark ? "#22d3ee" : "#0891b2",
        },
      },
      {
        id: "centroids-core",
        type: "circle",
        source: "centroids-src",
        paint: {
          "circle-radius": 6,
          "circle-color": [
            "match",
            ["get", "region"],
            "antakya",
            "#22d3ee",
            "jindires",
            "#2dd4bf",
            "nurdagi",
            "#f59e0b",
            "#38bdf8",
          ],
          "circle-stroke-width": 2,
          "circle-stroke-color": isDark ? "#040913" : "#ffffff",
        },
      },
    ],
  };
}

export function SpatialExplorer({
  theme = "dark",
  data = null,
  selectedRegion: controlledRegion,
  onChangeRegion,
  onSelectBuilding,
  onNavigatePage,
  apiOnline = false,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: SpatialExplorerProps) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);

  const [localRegion, setLocalRegion] = useState<RegionFilter>(controlledRegion ?? "all");
  const selectedRegion = onChangeRegion && controlledRegion ? controlledRegion : localRegion;
  const setSelectedRegion = onChangeRegion ?? setLocalRegion;
  const [mapReady, setMapReady] = useState(false);
  const [mapFailed, setMapFailed] = useState(() => !hasWebGLContext());
  const [cursorCoords, setCursorCoords] = useState<{ lat: number; lon: number } | null>(null);

  const [layers, setLayers] = useState({
    graticule: true,
    centroids: true,
    buildings: true,
  });

  const [geoJsonData, setGeoJsonData] = useState<RegionGeoJsonCollection | null>(null);
  const [geoLoading, setGeoLoading] = useState(false);
  const [geoError, setGeoError] = useState<{ code: number | null; message: string } | null>(null);
  const [loadedRegion, setLoadedRegion] = useState<string | null>(null);

  const [selectedFeature, setSelectedFeature] = useState<GeoJsonFeatureProperties | null>(null);
  const [lookupId, setLookupId] = useState("");
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState("");
  const [buildingDetail, setBuildingDetail] = useState<BuildingRecord | null>(null);

  useEffect(() => {
    const container = mapContainerRef.current;
    if (!container || mapFailed) return;

    let map: MapLibreMap;
    try {
      map = new MapLibreMap({
        container,
        style: createMapStyle(theme),
        center: SECTOR_CENTER,
        zoom: 8.1,
        attributionControl: false,
      });
    } catch {
      queueMicrotask(() => setMapFailed(true));
      return;
    }

    mapRef.current = map;
    map.addControl(new NavigationControl({ showCompass: true }), "top-right");

    map.on("load", () => {
      setMapReady(true);
    });

    map.on("mousemove", (e) => {
      setCursorCoords({ lat: e.lngLat.lat, lon: e.lngLat.lng });
    });

    map.on("click", "centroids-core", (e) => {
      const feat = e.features?.[0];
      const reg = feat?.properties?.region;
      if (reg === "antakya" || reg === "jindires" || reg === "nurdagi") {
        setSelectedRegion(reg);
      }
    });

    map.on("click", "live-buildings-fill", (e) => {
      const props = e.features?.[0]?.properties;
      if (props) {
        setSelectedFeature(props as GeoJsonFeatureProperties);
      }
    });

    map.on("click", "live-buildings-points", (e) => {
      const props = e.features?.[0]?.properties;
      if (props) {
        setSelectedFeature(props as GeoJsonFeatureProperties);
      }
    });

    return () => {
      setMapReady(false);
      mapRef.current = null;
      map.remove();
    };
    // Initialize MapLibre once; theme and layer updates are synced in separate effects.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const isDark = theme === "dark";
    try {
      map.setPaintProperty("bg", "background-color", isDark ? "#06111f" : "#eaf0f6");
      map.setPaintProperty(
        "graticule-lines",
        "line-color",
        isDark ? "rgba(56, 189, 248, 0.22)" : "rgba(18, 38, 58, 0.18)",
      );
    } catch {
      // Ignore if style is transitioning
    }
  }, [theme, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const setVis = (id: string, visible: boolean) => {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
      }
    };
    setVis("graticule-lines", layers.graticule);
    setVis("centroids-ring", layers.centroids);
    setVis("centroids-core", layers.centroids);
    setVis("live-buildings-fill", layers.buildings);
    setVis("live-buildings-points", layers.buildings);
  }, [layers, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource("live-buildings-src") as GeoJSONSource | undefined;
    if (!src) return;
    src.setData(
      (geoJsonData ?? {
        type: "FeatureCollection",
        features: [],
      }) as unknown as Parameters<GeoJSONSource["setData"]>[0],
    );
  }, [geoJsonData, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (selectedRegion === "all") {
      map.flyTo({ center: SECTOR_CENTER, zoom: 8.1, duration: 750 });
    } else {
      const meta = VERIFIED_REGIONS[selectedRegion];
      if (meta) {
        map.flyTo({
          center: [meta.centroidLon, meta.centroidLat],
          zoom: 12.2,
          duration: 850,
        });
      }
    }
  }, [selectedRegion, mapReady]);

  const handleLoadGeoJson = useCallback(async (region: "antakya" | "jindires" | "nurdagi") => {
    setGeoLoading(true);
    setGeoError(null);
    try {
      const result = await fetchRegionGeoJson(region);
      setGeoJsonData(result);
      setLoadedRegion(region);
      setSelectedRegion(region);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setGeoError({ code: err.status, message: err.detail || err.message });
      } else {
        setGeoError({
          code: null,
          message: err instanceof Error ? err.message : "Failed to load region GeoJSON.",
        });
      }
    } finally {
      setGeoLoading(false);
    }
  }, [setSelectedRegion]);

  const handleLookupBuilding = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      const trimmed = lookupId.trim();
      if (!trimmed) return;
      setLookupLoading(true);
      setLookupError("");
      setBuildingDetail(null);
      try {
        const detail = await fetchBuildingDetail(trimmed);
        setBuildingDetail(detail);
      } catch (err) {
        setLookupError(
          err instanceof Error ? err.message : "Unable to load building record.",
        );
      } finally {
        setLookupLoading(false);
      }
    },
    [lookupId],
  );

  const regionSummary = useMemo(() => {
    if (selectedRegion === "all") return null;
    return (
      data?.regions.regions.find(
        (r) => r.region.toLowerCase() === selectedRegion,
      ) ?? null
    );
  }, [data, selectedRegion]);

  const regionButtons: { id: RegionFilter; label: string }[] = [
    { id: "all", label: "All Regions" },
    { id: "antakya", label: "Antakya" },
    { id: "jindires", label: "Jindires" },
    { id: "nurdagi", label: "Nurdagi" },
  ];

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-module-kicker">
            02 · GEOSPATIAL WORKSTATION · MAPLIBRE GL
          </div>
          <h1 className="st-module-title">Spatial Explorer</h1>
          <p className="st-module-desc">
            Navigate verified EPSG:4326 study-region coordinates across Antakya,
            Jindires, and Nurdagi, toggle live GeoJSON footprint layers, and
            inspect building-level attributes when the FastAPI backend is
            connected.
          </p>
        </div>
        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Live GeoJSON Ready" : "▲ Reference Coordinates Only"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={!geoJsonData}
            onClick={() =>
              geoJsonData &&
              exportGeoJsonFile(`${loadedRegion ?? "sector"}_footprints.geojson`, geoJsonData)
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>Export GeoJSON</span>
          </button>
          <button
            type="button"
            className="st-btn-primary"
            disabled={geoLoading}
            onClick={() =>
              void handleLoadGeoJson(
                selectedRegion === "all" ? "antakya" : selectedRegion,
              )
            }
          >
            <RefreshCw size={14} className={geoLoading ? "spin" : ""} aria-hidden="true" />
            <span>
              {geoLoading
                ? "Loading GeoJSON…"
                : `Load ${formatRegionName(selectedRegion === "all" ? "antakya" : selectedRegion)} GeoJSON`}
            </span>
          </button>
        </div>
      </header>

      {apiError && (
        <ErrorBanner
          statusCode={apiStatusCode}
          message={apiError}
          onRetry={onRetry}
        />
      )}

      {geoError && (
        <ErrorBanner
          statusCode={geoError.code}
          message={geoError.message}
          loading={geoLoading}
          onRetry={() =>
            void handleLoadGeoJson(
              selectedRegion === "all" ? "antakya" : selectedRegion,
            )
          }
        />
      )}

      <div className="st-spatial-layout">
        <div className="st-map-shell">
          <div className="st-map-hud-top">
            <div className="st-map-chip-bar" role="group" aria-label="Study region navigation">
              {regionButtons.map((btn) => (
                <button
                  key={btn.id}
                  type="button"
                  className={selectedRegion === btn.id ? "active" : ""}
                  aria-pressed={selectedRegion === btn.id}
                  onClick={() => setSelectedRegion(btn.id)}
                >
                  {btn.label}
                </button>
              ))}
            </div>
          </div>

          {mapFailed ? (
            <div className="st-globe-fallback" style={{ position: "absolute", inset: 0 }}>
              <MapIcon size={36} aria-hidden="true" />
              <strong>MapLibre WebGL context unavailable</strong>
              <span style={{ fontSize: "0.82rem", maxWidth: "38ch" }}>
                Use the region sidebar to inspect verified EPSG:4326 centroids
                and query live building records.
              </span>
            </div>
          ) : (
            <div
              ref={mapContainerRef}
              className="st-map-canvas"
              data-testid="spatial-map-canvas"
              aria-label="Interactive MapLibre study region explorer"
            />
          )}

          <div className="st-map-coords" aria-live="polite">
            {cursorCoords
              ? `${cursorCoords.lat.toFixed(5)}°N, ${cursorCoords.lon.toFixed(5)}°E · EPSG:4326`
              : "Move cursor over map · EPSG:4326"}
          </div>

          <div className="st-map-legend" aria-label="Map layer legend">
            <strong style={{ fontSize: "0.68rem", fontFamily: "var(--st-font-mono)", letterSpacing: "0.06em" }}>
              LAYER LEGEND
            </strong>
            <div className="st-legend-item">
              <span className="st-legend-swatch" style={{ background: "#22d3ee" }} />
              <span>Antakya / Class 1</span>
            </div>
            <div className="st-legend-item">
              <span className="st-legend-swatch" style={{ background: "#f59e0b" }} />
              <span>Nurdagi / Class 2</span>
            </div>
            <div className="st-legend-item">
              <span className="st-legend-swatch" style={{ background: "#fb923c" }} />
              <span>Class 3 (Severe)</span>
            </div>
            <div className="st-legend-item">
              <span className="st-legend-swatch" style={{ background: "#f43f5e" }} />
              <span>Class 4 (Collapsed)</span>
            </div>
            <div className="st-legend-item">
              <span className="st-legend-swatch" style={{ background: "#2dd4bf" }} />
              <span>Jindires centroid</span>
            </div>
          </div>
        </div>

        <aside className="st-spatial-sidebar" aria-label="Map layers and inspector">
          <div className="st-card">
            <div className="st-card-head">
              <h2 className="st-card-title">Layer Controls</h2>
              <Layers size={15} aria-hidden="true" />
            </div>
            <label className="st-layer-toggle">
              <span>Coordinate Graticule</span>
              <input
                type="checkbox"
                checked={layers.graticule}
                onChange={(e) =>
                  setLayers((prev) => ({ ...prev, graticule: e.target.checked }))
                }
              />
            </label>
            <label className="st-layer-toggle">
              <span>Verified Region Centroids</span>
              <input
                type="checkbox"
                checked={layers.centroids}
                onChange={(e) =>
                  setLayers((prev) => ({ ...prev, centroids: e.target.checked }))
                }
              />
            </label>
            <label className="st-layer-toggle">
              <span>Live GeoJSON Footprints</span>
              <input
                type="checkbox"
                checked={layers.buildings}
                onChange={(e) =>
                  setLayers((prev) => ({ ...prev, buildings: e.target.checked }))
                }
              />
            </label>
            <small style={{ color: "var(--st-text-muted)", fontSize: "0.74rem" }}>
              {loadedRegion
                ? `Loaded ${formatCount(geoJsonData?.features.length)} live features for ${formatRegionName(loadedRegion)}.`
                : "No live building GeoJSON loaded yet."}
            </small>
          </div>

          <div className="st-card">
            <div className="st-card-head">
              <h2 className="st-card-title">
                {selectedRegion === "all"
                  ? "Study Sector Summary"
                  : `${formatRegionName(selectedRegion)} Cohort`}
              </h2>
              <Compass size={15} aria-hidden="true" />
            </div>
            {selectedRegion === "all" ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {Object.values(VERIFIED_REGIONS).map((meta) => (
                  <button
                    key={meta.region}
                    type="button"
                    className="st-layer-toggle"
                    onClick={() => setSelectedRegion(meta.region)}
                  >
                    <span>{meta.label}</span>
                    <code style={{ fontSize: "0.72rem" }}>
                      {formatCount(meta.geojsonFeatureCount)} ref
                    </code>
                  </button>
                ))}
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: "0.82rem" }}>
                <div>
                  <span style={{ color: "var(--st-text-muted)" }}>Centroid: </span>
                  <code>
                    {VERIFIED_REGIONS[selectedRegion].centroidLat.toFixed(5)}°N,{" "}
                    {VERIFIED_REGIONS[selectedRegion].centroidLon.toFixed(5)}°E
                  </code>
                </div>
                <div>
                  <span style={{ color: "var(--st-text-muted)" }}>Configured features: </span>
                  <strong>{formatCount(VERIFIED_REGIONS[selectedRegion].geojsonFeatureCount)}</strong>
                </div>
                <div>
                  <span style={{ color: "var(--st-text-muted)" }}>Live API count: </span>
                  <strong>{formatCount(regionSummary?.building_count)}</strong>
                </div>
              </div>
            )}
          </div>

          <div className="st-card">
            <div className="st-card-head">
              <h2 className="st-card-title">Building Lookup</h2>
              <Search size={15} aria-hidden="true" />
            </div>
            <form onSubmit={(e) => void handleLookupBuilding(e)} style={{ display: "flex", gap: 8 }}>
              <input
                type="text"
                className="st-input"
                style={{ flex: 1, minWidth: 0 }}
                value={lookupId}
                onChange={(e) => setLookupId(e.target.value)}
                placeholder="Enter building_id"
                aria-label="Building ID"
              />
              <button type="submit" className="st-btn-ghost" disabled={lookupLoading}>
                Find
              </button>
            </form>
            {lookupError && (
              <p style={{ margin: 0, fontSize: "0.78rem", color: "var(--st-accent-rose)" }}>
                {lookupError}
              </p>
            )}
            {(buildingDetail || selectedFeature) && (
              <div
                style={{
                  borderTop: "1px solid var(--st-border-subtle)",
                  paddingTop: 10,
                  fontSize: "0.8rem",
                  display: "flex",
                  flexDirection: "column",
                  gap: 4,
                }}
              >
                <strong>
                  ID: {String(buildingDetail?.building_id ?? selectedFeature?.building_id ?? "—")}
                </strong>
                <span>
                  Region:{" "}
                  {formatRegionName(
                    String(buildingDetail?.region ?? selectedFeature?.region ?? "—"),
                  )}
                </span>
                <span>
                  damage_lev:{" "}
                  {String(
                    buildingDetail?.damage_lev ??
                      selectedFeature?.damage_lev ??
                      buildingDetail?.damage_class ??
                      "—",
                  )}
                </span>
                <span>
                  Entropy:{" "}
                  {formatDecimal(
                    (buildingDetail?.normalized_entropy ??
                      selectedFeature?.normalized_entropy ??
                      selectedFeature?.entropy) as number | undefined,
                    3,
                  )}
                </span>
                {onSelectBuilding && onNavigatePage && (
                  <button
                    type="button"
                    className="st-btn-primary"
                    style={{ marginTop: 6, minHeight: 32 }}
                    onClick={() => {
                      const bId = String(
                        buildingDetail?.building_id ?? selectedFeature?.building_id ?? "",
                      );
                      onSelectBuilding(
                        bId,
                        buildingDetail ??
                          (selectedFeature
                            ? {
                                building_id: bId,
                                ...selectedFeature,
                              }
                            : null),
                      );
                      onNavigatePage("buildings");
                    }}
                  >
                    <Building2 size={13} aria-hidden="true" />
                    <span>Inspect in 3D Twin</span>
                  </button>
                )}
              </div>
            )}
          </div>

          <div className="st-disclaimer">
            <ShieldAlert size={16} aria-hidden="true" />
            <span>
              Centroids reflect verified EPSG:4326 reference coordinates. No
              synthetic building polygons or fictional live events are rendered.
            </span>
          </div>
        </aside>
      </div>
    </div>
  );
}
export default SpatialExplorer;
