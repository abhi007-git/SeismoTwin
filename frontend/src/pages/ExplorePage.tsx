import { useCallback, useEffect, useRef, useState } from "react";
import "maplibre-gl/dist/maplibre-gl.css";
import { Map as MapLibreMap, NavigationControl, setWorkerUrl } from "maplibre-gl";
import type { GeoJSONSource, MapMouseEvent, StyleSpecification } from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { ArrowRight, Download, Layers, RefreshCw, Search } from "lucide-react";
import { VERIFIED_REGIONS } from "../config/regions";
import { getChartThemeTokens } from "../config/themeTokens";
import {
  DashboardApiError,
  fetchBuildingDetail,
  fetchBuildingsViewport,
  fetchRegionGeoJson,
  formatCount,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  RegionGeoJsonCollection,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusPill } from "../components/ui/StatusPill";
import { exportGeoJsonFile } from "../utils/exports";

setWorkerUrl(maplibreWorkerUrl);

interface ExplorePageProps {
  theme: ThemeMode;
  selectedRegion: StudyRegionFilter;
  onChangeRegion: (r: StudyRegionFilter) => void;
  onInspectBuilding: (id: string, record: BuildingRecord | null) => void;
  apiOnline: boolean;
}

const SECTOR_CENTER: [number, number] = [36.5, 36.68];

function buildGraticule() {
  const features = [];
  for (let lon = 35.5; lon <= 37.5; lon += 0.25) {
    features.push({
      type: "Feature" as const,
      geometry: { type: "LineString" as const, coordinates: [[lon, 35.5], [lon, 37.8]] },
      properties: {},
    });
  }
  for (let lat = 35.5; lat <= 37.8; lat += 0.25) {
    features.push({
      type: "Feature" as const,
      geometry: { type: "LineString" as const, coordinates: [[35.5, lat], [37.5, lat]] },
      properties: {},
    });
  }
  return { type: "FeatureCollection" as const, features };
}

function buildCentroids() {
  return {
    type: "FeatureCollection" as const,
    features: Object.values(VERIFIED_REGIONS).map((meta) => ({
      type: "Feature" as const,
      geometry: { type: "Point" as const, coordinates: [meta.centroidLon, meta.centroidLat] },
      properties: { region: meta.region, label: meta.label, count: meta.geojsonFeatureCount },
    })),
  };
}

function createMapStyle(theme: ThemeMode): StyleSpecification {
  const isDark = theme === "dark";
  const ct = getChartThemeTokens(theme);
  return {
    version: 8,
    name: "SeismoTwin-Calm-Reference",
    sources: {
      graticule: { type: "geojson", data: buildGraticule() },
      centroids: { type: "geojson", data: buildCentroids() },
      buildings: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
    },
    layers: [
      {
        id: "bg",
        type: "background",
        paint: { "background-color": isDark ? "#12171e" : "#eef2f4" },
      },
      {
        id: "graticule-lines",
        type: "line",
        source: "graticule",
        paint: {
          "line-color": isDark ? "rgba(148, 163, 184, 0.14)" : "rgba(61, 74, 92, 0.14)",
          "line-width": 1,
        },
      },
      {
        id: "buildings-fill",
        type: "fill",
        source: "buildings",
        filter: ["in", ["geometry-type"], ["literal", ["Polygon", "MultiPolygon"]]],
        paint: {
          "fill-color": [
            "match",
            ["coalesce", ["get", "damage_lev"], ["get", "damage_class"], 0],
            1, ct.severity["1"],
            2, ct.severity["2"],
            3, ct.severity["3"],
            4, ct.severity["4"],
            ct.severity.unknown,
          ],
          "fill-opacity": 0.72,
        },
      },
      {
        id: "buildings-outline",
        type: "line",
        source: "buildings",
        filter: ["in", ["geometry-type"], ["literal", ["Polygon", "MultiPolygon"]]],
        paint: {
          "line-color": isDark ? "rgba(255,255,255,0.22)" : "rgba(17,24,39,0.22)",
          "line-width": 0.6,
        },
      },
      {
        id: "buildings-points",
        type: "circle",
        source: "buildings",
        filter: ["==", ["geometry-type"], "Point"],
        paint: {
          "circle-radius": 4.2,
          "circle-color": [
            "match",
            ["coalesce", ["get", "damage_lev"], ["get", "damage_class"], 0],
            1, ct.severity["1"],
            2, ct.severity["2"],
            3, ct.severity["3"],
            4, ct.severity["4"],
            ct.severity.unknown,
          ],
          "circle-stroke-width": 0.8,
          "circle-stroke-color": isDark ? "#0f1318" : "#ffffff",
        },
      },
      {
        id: "centroids-ring",
        type: "circle",
        source: "centroids",
        paint: {
          "circle-radius": 18,
          "circle-color": isDark ? "rgba(45, 212, 191, 0.16)" : "rgba(15, 118, 110, 0.12)",
          "circle-stroke-width": 1.4,
          "circle-stroke-color": isDark ? "#2dd4bf" : "#0f766e",
        },
      },
      {
        id: "centroids-core",
        type: "circle",
        source: "centroids",
        paint: {
          "circle-radius": 5.5,
          "circle-color": isDark ? "#2dd4bf" : "#0f766e",
          "circle-stroke-width": 2,
          "circle-stroke-color": isDark ? "#0f1318" : "#ffffff",
        },
      },
    ],
  };
}

function hasWebGL(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const c = document.createElement("canvas");
    return Boolean(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export function ExplorePage({
  theme,
  selectedRegion,
  onChangeRegion,
  onInspectBuilding,
  apiOnline,
}: ExplorePageProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [webglOk] = useState(() => hasWebGL());

  const [damageFilter, setDamageFilter] = useState<string>("all");
  const [showCentroids, setShowCentroids] = useState(true);
  const [geoJson, setGeoJson] = useState<RegionGeoJsonCollection | null>(null);
  const [loadedMode, setLoadedMode] = useState<string>("");
  const [loadingMap, setLoadingMap] = useState(false);
  const [mapError, setMapError] = useState<{ code: number | null; message: string } | null>(null);

  const [searchId, setSearchId] = useState("");
  const [detail, setDetail] = useState<BuildingRecord | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  const loadBuildingById = useCallback(async (id: string) => {
    setDetailLoading(true);
    setDetailError("");
    try {
      const rec = await fetchBuildingDetail(id);
      setDetail(rec);
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Could not load building record.");
      setDetail(null);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!webglOk || !containerRef.current) return;
    const map = new MapLibreMap({
      container: containerRef.current,
      style: createMapStyle(theme),
      center: SECTOR_CENTER,
      zoom: 8.6,
      attributionControl: false,
    });
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => setMapReady(true));
    map.on("click", ["buildings-fill", "buildings-points"], (e: MapMouseEvent & { features?: Array<{ properties?: Record<string, unknown> }> }) => {
      const f = e.features?.[0];
      const bid = f?.properties?.building_id;
      if (bid) {
        setSearchId(String(bid));
        void loadBuildingById(String(bid));
      }
    });
    mapRef.current = map;
    return () => {
      setMapReady(false);
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [webglOk, loadBuildingById]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.setStyle(createMapStyle(theme));
    map.once("style.load", () => {
      setMapReady(true);
      const src = map.getSource("buildings") as GeoJSONSource | undefined;
      if (src && geoJson) src.setData(geoJson as unknown as Parameters<GeoJSONSource["setData"]>[0]);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [theme]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const vis = showCentroids ? "visible" : "none";
    if (map.getLayer("centroids-ring")) map.setLayoutProperty("centroids-ring", "visibility", vis);
    if (map.getLayer("centroids-core")) map.setLayoutProperty("centroids-core", "visibility", vis);
  }, [showCentroids, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (selectedRegion === "all") {
      map.flyTo({ center: SECTOR_CENTER, zoom: 8.6, duration: 650 });
    } else {
      const meta = VERIFIED_REGIONS[selectedRegion];
      if (meta) map.flyTo({ center: [meta.centroidLon, meta.centroidLat], zoom: 12.6, duration: 750 });
    }
  }, [selectedRegion, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const src = map.getSource("buildings") as GeoJSONSource | undefined;
    if (!src) return;
    if (!geoJson) {
      src.setData({ type: "FeatureCollection", features: [] });
      return;
    }
    const filtered =
      damageFilter === "all"
        ? geoJson
        : {
            ...geoJson,
            features: geoJson.features.filter(
              (f) => String(f.properties?.damage_lev ?? f.properties?.damage_class ?? "") === damageFilter,
            ),
          };
    src.setData(filtered as unknown as Parameters<GeoJSONSource["setData"]>[0]);
  }, [geoJson, damageFilter, mapReady]);

  const autoLoadedMapRef = useRef(false);
  useEffect(() => {
    if (!apiOnline || autoLoadedMapRef.current || geoJson) return;
    autoLoadedMapRef.current = true;
    const targetRegion = selectedRegion === "all" ? "nurdagi" : selectedRegion;
    if (targetRegion === "nurdagi") {
      void fetchRegionGeoJson("nurdagi")
        .then((result) => {
          setGeoJson(result);
          setLoadedMode(`Nurdagi GeoJSON (${formatCount(result.features.length)} footprints)`);
          if (selectedRegion === "all") onChangeRegion("nurdagi");
        })
        .catch(() => {});
    } else {
      void fetchBuildingsViewport({ region: targetRegion, limit: 1500 })
        .then((res) => {
          setGeoJson({
            type: "FeatureCollection",
            features: res.buildings
              .filter((x) => typeof x.longitude === "number" && typeof x.latitude === "number")
              .map((x) => ({
                type: "Feature",
                geometry: { type: "Point", coordinates: [x.longitude, x.latitude] },
                properties: {
                  building_id: x.building_id,
                  region: x.region,
                  damage_lev: x.damage_lev,
                },
              })),
          });
          setLoadedMode(`${formatRegionName(targetRegion)} viewport (${formatCount(res.returned)} of ${formatCount(res.total)})`);
        })
        .catch(() => {});
    }
  }, [apiOnline, geoJson, selectedRegion, onChangeRegion]);

  const handleLoadFootprints = useCallback(
    async (region: "antakya" | "jindires" | "nurdagi") => {
      setLoadingMap(true);
      setMapError(null);
      try {
        const result = await fetchRegionGeoJson(region);
        setGeoJson(result);
        setLoadedMode(`${formatRegionName(region)} GeoJSON (${formatCount(result.features.length)} features)`);
        onChangeRegion(region);
      } catch (err) {
        if (err instanceof DashboardApiError) setMapError({ code: err.status, message: err.detail });
        else setMapError({ code: null, message: err instanceof Error ? err.message : "Failed to load footprints." });
      } finally {
        setLoadingMap(false);
      }
    },
    [onChangeRegion],
  );

  const handleLoadViewport = useCallback(async () => {
    const map = mapRef.current;
    setLoadingMap(true);
    setMapError(null);
    try {
      const b = map?.getBounds();
      const res = await fetchBuildingsViewport({
        region: selectedRegion === "all" ? undefined : selectedRegion,
        min_lon: b ? b.getWest() : undefined,
        max_lon: b ? b.getEast() : undefined,
        min_lat: b ? b.getSouth() : undefined,
        max_lat: b ? b.getNorth() : undefined,
        limit: 1200,
      });
      const fc: RegionGeoJsonCollection = {
        type: "FeatureCollection",
        features: res.buildings
          .filter((x) => typeof x.longitude === "number" && typeof x.latitude === "number")
          .map((x) => ({
            type: "Feature",
            geometry: { type: "Point", coordinates: [x.longitude, x.latitude] },
            properties: {
              building_id: x.building_id,
              region: x.region,
              damage_lev: x.damage_lev,
              mlp_pred: x.mlp_predicted,
              gcn_pred: x.gcn_predicted,
            },
          })),
      };
      setGeoJson(fc);
      setLoadedMode(`Viewport sample (${formatCount(res.returned)} of ${formatCount(res.total)})`);
    } catch (err) {
      if (err instanceof DashboardApiError) setMapError({ code: err.status, message: err.detail });
      else setMapError({ code: null, message: err instanceof Error ? err.message : "Viewport query failed." });
    } finally {
      setLoadingMap(false);
    }
  }, [selectedRegion]);

  return (
    <div className="sx-stack">
      <PageHeader
        breadcrumb="Workspace / Explore"
        title="Explore study regions"
        description="Select Antakya, Jindires, or Nurdagi to load real building footprints (EPSG:4326) or a lightweight viewport sample, filter by damage class, and click any building to inspect it."
        status={<StatusPill tone={apiOnline ? "ok" : "warn"} label={loadedMode || (apiOnline ? "Ready to load" : "Offline reference mode")} />}
        actions={
          <button
            type="button"
            className="sx-btn"
            disabled={!geoJson}
            onClick={() => geoJson && exportGeoJsonFile(`seismotwin_${selectedRegion}.geojson`, geoJson)}
          >
            <Download size={14} />
            <span>Export GeoJSON</span>
          </button>
        }
      />

      {mapError && <ErrorBanner statusCode={mapError.code} message={mapError.message} />}

      <div className="sx-filter-bar">
        <label className="sx-field">
          Study region
          <select
            className="sx-select"
            value={selectedRegion}
            onChange={(e) => onChangeRegion(e.target.value as StudyRegionFilter)}
          >
            <option value="all">All regions overview</option>
            <option value="antakya">Antakya (23,167)</option>
            <option value="jindires">Jindires (6,081)</option>
            <option value="nurdagi">Nurdagi (874)</option>
          </select>
        </label>

        <label className="sx-field">
          Damage class filter
          <select
            className="sx-select"
            value={damageFilter}
            onChange={(e) => setDamageFilter(e.target.value)}
          >
            <option value="all">All classes (1–4)</option>
            <option value="1">Class 1 · Minor / Intact</option>
            <option value="2">Class 2 · Moderate</option>
            <option value="3">Class 3 · Severe</option>
            <option value="4">Class 4 · Collapse Risk</option>
          </select>
        </label>

        <label className="sx-checkbox">
          <input
            type="checkbox"
            checked={showCentroids}
            onChange={(e) => setShowCentroids(e.target.checked)}
          />
          <span>Show region centroids</span>
        </label>

        <div style={{ display: "flex", gap: 8, marginLeft: "auto", flexWrap: "wrap" }}>
          <button
            type="button"
            className="sx-btn"
            disabled={loadingMap}
            onClick={() => void handleLoadViewport()}
          >
            <Layers size={14} />
            <span>Load viewport sample</span>
          </button>
          <button
            type="button"
            className="sx-btn sx-btn-primary"
            disabled={loadingMap}
            onClick={() =>
              void handleLoadFootprints(selectedRegion === "all" ? "nurdagi" : selectedRegion)
            }
          >
            <RefreshCw size={14} className={loadingMap ? "spin" : ""} />
            <span>
              {loadingMap
                ? "Loading…"
                : `Load ${selectedRegion === "all" ? "Nurdagi" : formatRegionName(selectedRegion)} GeoJSON`}
            </span>
          </button>
        </div>
      </div>

      <div className="sx-explore-layout">
        <div className="sx-map-frame">
          {webglOk ? (
            <div ref={containerRef} className="sx-map-canvas" aria-label="Interactive MapLibre GL building map" />
          ) : (
            <div className="st-empty-state" style={{ margin: 24 }}>
              <h3>Interactive WebGL map unavailable</h3>
              <p>Use the building ID lookup panel on the right to inspect records directly from the API.</p>
            </div>
          )}
          <div className="sx-map-legend" aria-label="Map legend">
            <strong style={{ color: "var(--st-text-primary)", fontSize: "0.75rem" }}>Damage class (damage_lev)</strong>
            {[
              { c: "1", label: "Class 1 · Minor / Intact" },
              { c: "2", label: "Class 2 · Moderate" },
              { c: "3", label: "Class 3 · Severe" },
              { c: "4", label: "Class 4 · Collapse Risk" },
            ].map((row) => (
              <div key={row.c} className="sx-legend-row">
                <span className={`sx-sev-dot`} style={{ background: `var(--st-severity-${row.c})` }} />
                <span>{row.label}</span>
              </div>
            ))}
          </div>
        </div>

        <aside className="sx-card sx-stack" style={{ gap: 14 }}>
          <div>
            <h2 className="sx-card-title">Find a building</h2>
            <p className="sx-card-desc">Click any footprint on the map or enter a canonical building ID.</p>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (searchId.trim()) void loadBuildingById(searchId.trim());
            }}
            style={{ display: "flex", gap: 8 }}
          >
            <input
              type="text"
              className="sx-input"
              style={{ flex: 1, minWidth: 0 }}
              placeholder="e.g. NURDAGI_000026"
              value={searchId}
              onChange={(e) => setSearchId(e.target.value)}
              aria-label="Building ID"
            />
            <button type="submit" className="sx-btn sx-btn-primary" disabled={detailLoading}>
              <Search size={14} />
            </button>
          </form>

          {detailError && <p style={{ margin: 0, fontSize: "0.82rem", color: "var(--st-status-error)" }}>{detailError}</p>}

          {detail ? (
            <div className="sx-stack" style={{ gap: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <code style={{ fontSize: "0.86rem", fontWeight: 600 }}>{String(detail.building_id)}</code>
                {detail.damage_lev !== undefined && (
                  <span className={`sx-sev sx-sev-${String(detail.damage_lev)}`}>
                    <span className="sx-sev-dot" />
                    Class {String(detail.damage_lev)}
                  </span>
                )}
              </div>
              <div className="sx-kv-grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
                <div className="sx-kv-item">
                  <span>Region</span>
                  <strong>{formatRegionName(String(detail.region ?? ""))}</strong>
                </div>
                <div className="sx-kv-item">
                  <span>Entropy (uncertainty)</span>
                  <strong>{formatDecimal(detail.normalized_entropy, 3)}</strong>
                </div>
                <div className="sx-kv-item">
                  <span>MLP prediction</span>
                  <strong>Class {String(detail.mlp_predicted ?? "—")}</strong>
                </div>
                <div className="sx-kv-item">
                  <span>GCN prediction</span>
                  <strong>Class {String(detail.gcn_predicted ?? "—")}</strong>
                </div>
              </div>
              <button
                type="button"
                className="sx-btn sx-btn-primary"
                onClick={() => onInspectBuilding(String(detail.building_id), detail)}
              >
                <span>Open in Assess</span>
                <ArrowRight size={14} />
              </button>
            </div>
          ) : (
            <p style={{ margin: 0, fontSize: "0.84rem", color: "var(--st-text-muted)" }}>
              No building selected yet. Start by loading <strong>Nurdagi GeoJSON</strong> (smallest, fastest) or a viewport sample, then click a point.
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}
