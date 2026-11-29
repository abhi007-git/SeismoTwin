import { AlertTriangle, Compass, ShieldAlert } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import type { HealthResponse, UncertaintySummary } from "../../types/dashboard";
import { MOTION_EASE } from "../../config/motion";
import { formatCount, formatPercent } from "../../services/dashboardApi";
import { AnimatedNumber } from "../motion/AnimatedNumber";

interface ResearchStatusProps {
  uncertainty: UncertaintySummary | undefined;
  researchQualification: string | undefined;
  buildingCount: number | null;
  health: HealthResponse | null;
  loading: boolean;
}

export function ResearchStatus({
  uncertainty,
  researchQualification,
  buildingCount,
  health,
  loading,
}: ResearchStatusProps) {
  const shouldReduceMotion = useReducedMotion();

  const disagreementShare =
    uncertainty && buildingCount && buildingCount > 0
      ? uncertainty.model_disagreement_count / buildingCount
      : null;

  const entropyPercent =
    uncertainty && Number.isFinite(uncertainty.mean_normalized_entropy)
      ? Math.min(Math.max(uncertainty.mean_normalized_entropy * 100, 0), 100)
      : 0;

  const simulationDatasetCount = health?.simulation_datasets
    ? Object.keys(health.simulation_datasets).length
    : null;

  return (
    <div className="research-grid">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <div className="panel-kicker">
              UNCERTAINTY TELEMETRY · OVERVIEW.UNCERTAINTY
            </div>
            <h2>Predictive Uncertainty Summary</h2>
            <p>
              Normalized predictive entropy and cross-architecture disagreement
              between MLP and GCN
            </p>
          </div>
          <span className="panel-icon" aria-hidden="true">
            <Compass size={16} />
          </span>
        </div>

        {loading && !uncertainty ? (
          <div className="panel-state">Loading uncertainty telemetry…</div>
        ) : !uncertainty ? (
          <div className="panel-state">
            Uncertainty summary is unavailable from the API.
          </div>
        ) : (
          <div className="uncertainty-body">
            <div className="uncertainty-kpis">
              <div className="uncertainty-stat">
                <span className="uncertainty-stat-label">
                  MEAN NORMALIZED ENTROPY
                </span>
                <strong className="uncertainty-stat-value">
                  <AnimatedNumber
                    value={uncertainty.mean_normalized_entropy}
                    format="decimal"
                    decimals={3}
                  />
                </strong>
                <div className="entropy-track" aria-hidden="true">
                  <motion.div
                    className="entropy-fill"
                    initial={shouldReduceMotion ? false : { scaleX: 0 }}
                    animate={{ scaleX: 1 }}
                    transition={{ duration: 0.65, ease: MOTION_EASE }}
                    style={{
                      width: `${entropyPercent}%`,
                      transformOrigin: "left center",
                    }}
                  />
                </div>
                <span className="uncertainty-stat-note">
                  Scale 0.000 (certain) to 1.000 (maximum class entropy)
                </span>
              </div>

              <div className="uncertainty-stat">
                <span className="uncertainty-stat-label">
                  MODEL DISAGREEMENT COUNT
                </span>
                <strong className="uncertainty-stat-value">
                  <AnimatedNumber
                    value={uncertainty.model_disagreement_count}
                    format="integer"
                  />
                </strong>
                <span className="uncertainty-stat-note">
                  {disagreementShare !== null
                    ? `${formatPercent(disagreementShare)} of ${formatCount(buildingCount)} buildings receive divergent MLP vs. GCN classes`
                    : "Buildings with divergent MLP vs. GCN predictions"}
                </span>
              </div>
            </div>

            {health && (
              <div className="system-inventory-strip">
                <div>
                  <span>HEALTH INDEXED BUILDINGS</span>
                  <strong>{formatCount(health.building_count)}</strong>
                </div>
                <div>
                  <span>SIMULATION TABLES</span>
                  <strong>
                    {simulationDatasetCount !== null
                      ? String(simulationDatasetCount)
                      : "—"}
                  </strong>
                </div>
                <div>
                  <span>STATISTICAL COMPARISONS</span>
                  <strong>{formatCount(health.statistical_comparisons)}</strong>
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      <section className="panel qualification-panel">
        <div className="panel-heading">
          <div>
            <div className="panel-kicker kicker-amber">
              PROVENANCE &amp; SCOPE BOUNDARY
            </div>
            <h2>Research Qualification &amp; Provenance</h2>
            <p>
              Mandatory interpretation constraints from backend verification
            </p>
          </div>
          <span className="panel-icon icon-amber" aria-hidden="true">
            <ShieldAlert size={16} />
          </span>
        </div>

        <div className="qualification-callout" role="note">
          <AlertTriangle size={18} aria-hidden="true" />
          <div>
            <strong>API Research Qualification</strong>
            <p>
              {loading && !researchQualification
                ? "Retrieving qualification statement from API…"
                : researchQualification ||
                  "No research qualification statement returned by the API."}
            </p>
          </div>
        </div>

        <ul className="provenance-list">
          <li>
            <strong>Validation regime:</strong> Reported MLP and GCN scores come
            from out-of-fold spatially blocked evaluation rather than random
            row splits.
          </li>
          <li>
            <strong>Label provenance:</strong> Damage labels have unresolved
            independent ground-truth provenance and should not be treated as
            field-audited structural engineering inspections.
          </li>
          <li>
            <strong>Spatial graph semantics:</strong> Proximity edges in the GCN
            capture nearby-building spatial connectivity, not verified utility,
            road, or infrastructure networks.
          </li>
        </ul>
      </section>
    </div>
  );
}
