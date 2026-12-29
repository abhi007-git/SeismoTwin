import { lazy, Suspense, useCallback, useMemo, useState } from "react";
import { useReducedMotion } from "motion/react";
import {
  Download,
  RefreshCw,
  Search,
  ShieldAlert,
  Waypoints,
} from "lucide-react";
import {
  DashboardApiError,
  fetchBuildingDetail,
  fetchBuildings,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  PageId,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import type { DamageClassLevel } from "../components/three/BuildingTwin3D";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { exportJsonFile } from "../utils/exports";

const BuildingTwin3D = lazy(() => import("../components/three/BuildingTwin3D"));

interface ArchetypePreset {
  id: string;
  label: string;
  subtitle: string;
  floors: number;
  widthM: number;
  depthM: number;
  damageLevel: DamageClassLevel;
}

const ARCHETYPE_PRESETS: ArchetypePreset[] = [
  {
    id: "rc-midrise-5",
    label: "RC Mid-Rise (5-Storey)",
    subtitle: "Illustrative archetype · Not a live record",
    floors: 5,
    widthM: 14,
    depthM: 11,
    damageLevel: 2,
  },
  {
    id: "corner-block-7",
    label: "Corner Frame Block (7-Storey)",
    subtitle: "Illustrative archetype · Not a live record",
    floors: 7,
    widthM: 16,
    depthM: 12,
    damageLevel: 3,
  },
  {
    id: "lowrise-masonry-3",
    label: "Low-Rise Structure (3-Storey)",
    subtitle: "Illustrative archetype · Not a live record",
    floors: 3,
    widthM: 12,
    depthM: 10,
    damageLevel: 1,
  },
  {
    id: "slender-tower-9",
    label: "Slender Tower (9-Storey)",
    subtitle: "Illustrative archetype · Not a live record",
    floors: 9,
    widthM: 12,
    depthM: 11,
    damageLevel: 4,
  },
];

function parseDamageLevel(raw: unknown, fallback: DamageClassLevel = 2): DamageClassLevel {
  const num = Number(raw);
  if (num === 1 || num === 2 || num === 3 || num === 4) return num;
  return fallback;
}

export interface BuildingIntelligenceProps {
  theme: ThemeMode;
  selectedRegion: StudyRegionFilter;
  onChangeRegion: (region: StudyRegionFilter) => void;
  selectedBuildingId: string;
  selectedBuildingRecord: BuildingRecord | null;
  onSelectBuilding: (id: string, record: BuildingRecord | null) => void;
  onNavigatePage: (page: PageId) => void;
  apiOnline: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

export function BuildingIntelligence({
  theme,
  selectedRegion,
  onChangeRegion,
  selectedBuildingId,
  selectedBuildingRecord,
  onSelectBuilding,
  onNavigatePage,
  apiOnline,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: BuildingIntelligenceProps) {
  const shouldReduceMotion = useReducedMotion();
  const [searchId, setSearchId] = useState(selectedBuildingId);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState<{ code: number | null; message: string } | null>(null);
  const [liveCandidates, setLiveCandidates] = useState<BuildingRecord[]>([]);
  const [candidatesLoading, setCandidatesLoading] = useState(false);

  const [archetypeId, setArchetypeId] = useState<string>(ARCHETYPE_PRESETS[0].id);
  const [manualDamageLevel, setManualDamageLevel] = useState<DamageClassLevel | null>(null);

  const activeArchetype = useMemo(
    () => ARCHETYPE_PRESETS.find((a) => a.id === archetypeId) ?? ARCHETYPE_PRESETS[0],
    [archetypeId],
  );

  const previewDamageLevel: DamageClassLevel =
    manualDamageLevel ??
    (selectedBuildingRecord
      ? parseDamageLevel(
          selectedBuildingRecord.damage_lev ?? selectedBuildingRecord.damage_class,
          2,
        )
      : activeArchetype.damageLevel);
  const setPreviewDamageLevel = setManualDamageLevel;

  const isLiveRecord = selectedBuildingRecord !== null;
  const displayLabel = isLiveRecord
    ? `Building ${String(selectedBuildingRecord.building_id)}`
    : activeArchetype.label;

  const floors = isLiveRecord && typeof selectedBuildingRecord.floors === "number"
    ? selectedBuildingRecord.floors
    : isLiveRecord && typeof selectedBuildingRecord.height_m === "number"
      ? Math.max(2, Math.round(selectedBuildingRecord.height_m / 3))
      : activeArchetype.floors;

  const widthM = isLiveRecord && typeof selectedBuildingRecord.footprint_area_m2 === "number"
    ? Math.max(8, Math.sqrt(selectedBuildingRecord.footprint_area_m2) * 1.15)
    : activeArchetype.widthM;

  const depthM = isLiveRecord && typeof selectedBuildingRecord.footprint_area_m2 === "number"
    ? Math.max(8, Math.sqrt(selectedBuildingRecord.footprint_area_m2) * 0.87)
    : activeArchetype.depthM;

  const handleLookup = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      const trimmed = searchId.trim();
      if (!trimmed) return;
      setLookupLoading(true);
      setLookupError(null);
      try {
        const record = await fetchBuildingDetail(trimmed);
        onSelectBuilding(String(record.building_id), record);
        setManualDamageLevel(
          parseDamageLevel(record.damage_lev ?? record.damage_class, 2),
        );
      } catch (err) {
        if (err instanceof DashboardApiError) {
          setLookupError({ code: err.status, message: err.detail || err.message });
        } else {
          setLookupError({
            code: null,
            message: err instanceof Error ? err.message : "Unable to load building record.",
          });
        }
      } finally {
        setLookupLoading(false);
      }
    },
    [searchId, onSelectBuilding],
  );

  const handleLoadRegionSample = useCallback(async () => {
    setCandidatesLoading(true);
    setLookupError(null);
    try {
      const res = await fetchBuildings({
        region: selectedRegion === "all" ? undefined : selectedRegion,
        limit: 12,
        offset: 0,
      });
      setLiveCandidates(res.items);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setLookupError({ code: err.status, message: err.detail || err.message });
      } else {
        setLookupError({
          code: null,
          message: err instanceof Error ? err.message : "Unable to load building list.",
        });
      }
    } finally {
      setCandidatesLoading(false);
    }
  }, [selectedRegion]);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-meta-line">
            <span>WORKSPACE 03</span>
            <span className="st-meta-sep">·</span>
            <span>STRUCTURAL DIGITAL TWIN</span>
            <span className="st-meta-sep">·</span>
            <span>THREE.JS INSPECTOR</span>
          </div>
          <h1 className="st-module-title">Building Intelligence</h1>
          <p className="st-module-desc">
            Search live building records by ID or preview structural geometry
            with an interactive 3D twin. Estimated dimensions and illustrative
            damage-state animations are explicitly labeled and never presented
            as validated engineering simulations.
          </p>
        </div>

        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Backend Live" : "▲ Archetype Preview Mode"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            onClick={() =>
              exportJsonFile(
                isLiveRecord
                  ? `building_${String(selectedBuildingRecord.building_id)}.json`
                  : `illustrative_archetype_${activeArchetype.id}.json`,
                isLiveRecord
                  ? selectedBuildingRecord
                  : {
                      source: "illustrative_archetype_not_live_record",
                      ...activeArchetype,
                      previewDamageLevel,
                    },
              )
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>Export JSON</span>
          </button>
        </div>
      </header>

      <div className="st-context-strip">
        <div className="st-context-group">
          <span className="st-context-label">Region Context</span>
          <div className="st-segmented" role="group" aria-label="Filter study region">
            {(["all", "antakya", "jindires", "nurdagi"] as StudyRegionFilter[]).map((r) => (
              <button
                key={r}
                type="button"
                className={selectedRegion === r ? "active" : ""}
                onClick={() => onChangeRegion(r)}
              >
                {r === "all" ? "All Regions" : formatRegionName(r)}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={(e) => void handleLookup(e)} className="st-lookup-form">
          <input
            type="text"
            className="st-input st-lookup-input"
            value={searchId}
            onChange={(e) => setSearchId(e.target.value)}
            placeholder="Lookup live building_id…"
            aria-label="Lookup building ID"
          />
          <button type="submit" className="st-btn-primary" disabled={lookupLoading}>
            <Search size={14} aria-hidden="true" />
            <span>{lookupLoading ? "Loading…" : "Load"}</span>
          </button>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={candidatesLoading}
            onClick={() => void handleLoadRegionSample()}
          >
            <RefreshCw size={14} className={candidatesLoading ? "spin" : ""} aria-hidden="true" />
            <span>Browse</span>
          </button>
        </form>
      </div>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}

      {lookupError && (
        <ErrorBanner
          statusCode={lookupError.code}
          message={lookupError.message}
          loading={lookupLoading || candidatesLoading}
          onRetry={() => void handleLoadRegionSample()}
        />
      )}

      <div className="st-building-layout">
        <Suspense
          fallback={
            <div className="st-twin-stage" style={{ alignItems: "center", justifyContent: "center" }}>
              <span style={{ color: "var(--st-text-muted)", fontSize: "0.86rem" }}>
                Initializing 3D Building Twin…
              </span>
            </div>
          }
        >
          <BuildingTwin3D
            buildingLabel={displayLabel}
            floors={floors}
            widthM={widthM}
            depthM={depthM}
            damageLevel={previewDamageLevel}
            onChangeDamageLevel={setPreviewDamageLevel}
            theme={theme}
            isEstimatedGeometry={
              !isLiveRecord || typeof selectedBuildingRecord.height_m !== "number"
            }
            reducedMotion={Boolean(shouldReduceMotion)}
          />
        </Suspense>

        <aside style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="st-card">
            <div className="st-card-head">
              <div>
                <h2 className="st-card-title">
                  {isLiveRecord ? "Selected Building Record" : "Illustrative Archetype"}
                </h2>
                <p className="st-card-sub">
                  {isLiveRecord
                    ? "Loaded verbatim from /api/v1/buildings/{id}"
                    : "Visual reference geometry · Not a dataset record"}
                </p>
              </div>
              {isLiveRecord && (
                <button
                  type="button"
                  className="st-link-btn"
                  onClick={() => onSelectBuilding("", null)}
                >
                  Clear
                </button>
              )}
            </div>

            {!isLiveRecord && (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <span className="st-context-label">Preview Structure</span>
                <select
                  className="st-select"
                  value={archetypeId}
                  onChange={(e) => {
                    const next = ARCHETYPE_PRESETS.find((a) => a.id === e.target.value);
                    setArchetypeId(e.target.value);
                    if (next) setPreviewDamageLevel(next.damageLevel);
                  }}
                  aria-label="Select illustrative building archetype"
                >
                  {ARCHETYPE_PRESETS.map((preset) => (
                    <option key={preset.id} value={preset.id}>
                      {preset.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <hr className="st-divider" />

            <div className="st-kv-grid">
              <div className="st-kv-item">
                <span>Source Status</span>
                <strong>{isLiveRecord ? "Live API Record" : "Illustrative Only"}</strong>
              </div>
              <div className="st-kv-item">
                <span>Region</span>
                <strong>
                  {isLiveRecord
                    ? formatRegionName(String(selectedBuildingRecord.region ?? ""))
                    : selectedRegion === "all"
                      ? "Not bound"
                      : formatRegionName(selectedRegion)}
                </strong>
              </div>
              <div className="st-kv-item">
                <span>Observed damage_lev</span>
                <strong>
                  {isLiveRecord
                    ? String(selectedBuildingRecord.damage_lev ?? selectedBuildingRecord.damage_class ?? "—")
                    : "—"}
                </strong>
              </div>
              <div className="st-kv-item">
                <span>Preview State</span>
                <strong>Class {previewDamageLevel}</strong>
              </div>
              <div className="st-kv-item">
                <span>MLP Prediction</span>
                <strong>{isLiveRecord ? String(selectedBuildingRecord.mlp_prediction ?? "—") : "—"}</strong>
              </div>
              <div className="st-kv-item">
                <span>GCN Prediction</span>
                <strong>{isLiveRecord ? String(selectedBuildingRecord.gcn_prediction ?? "—") : "—"}</strong>
              </div>
              <div className="st-kv-item">
                <span>Normalized Entropy</span>
                <strong>
                  {isLiveRecord
                    ? formatDecimal(
                        selectedBuildingRecord.normalized_entropy ??
                          selectedBuildingRecord.entropy,
                        3,
                      )
                    : "—"}
                </strong>
              </div>
              <div className="st-kv-item">
                <span>Spatial Degree</span>
                <strong>
                  {isLiveRecord && typeof selectedBuildingRecord.spatial_degree === "number"
                    ? selectedBuildingRecord.spatial_degree
                    : "—"}
                </strong>
              </div>
            </div>

            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", paddingTop: 4 }}>
              <button
                type="button"
                className="st-btn-ghost"
                style={{ flex: 1 }}
                onClick={() => onNavigatePage("spatial-network")}
              >
                <Waypoints size={14} aria-hidden="true" />
                <span>Inspect Network</span>
              </button>
              <button
                type="button"
                className="st-btn-ghost"
                style={{ flex: 1 }}
                onClick={() => onNavigatePage("spatial-explorer")}
              >
                <span>Open on Map</span>
              </button>
            </div>
          </div>

          {liveCandidates.length > 0 && (
            <div className="st-card">
              <h2 className="st-card-title">Live Building Candidates</h2>
              <div className="st-table-wrap">
                <table className="st-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Region</th>
                      <th>Class</th>
                    </tr>
                  </thead>
                  <tbody>
                    {liveCandidates.map((item, idx) => {
                      const idStr = String(item.building_id ?? idx);
                      const active = idStr === selectedBuildingId;
                      return (
                        <tr
                          key={idStr}
                          className={`is-clickable ${active ? "is-selected" : ""}`}
                          onClick={() => {
                            onSelectBuilding(idStr, item);
                            setPreviewDamageLevel(
                              parseDamageLevel(item.damage_lev ?? item.damage_class, 2),
                            );
                          }}
                        >
                          <td><code>{idStr}</code></td>
                          <td>{formatRegionName(String(item.region ?? ""))}</td>
                          <td>{String(item.damage_lev ?? item.damage_class ?? "—")}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="st-disclaimer">
            <ShieldAlert size={16} aria-hidden="true" />
            <span>
              The 3D twin animates an illustrative visual damage progression
              (fissures, subtle drift, dust) for communication only. It is not a
              finite-element structural engineering solver.
            </span>
          </div>
        </aside>
      </div>
    </div>
  );
}

export default BuildingIntelligence;
