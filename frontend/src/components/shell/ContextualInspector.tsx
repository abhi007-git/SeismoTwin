import { useEffect, useRef } from "react";
import { AlertTriangle, Compass, Layers3, ShieldAlert, X } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { InspectorTarget } from "../../types/dashboard";
import { VERIFIED_REGIONS } from "../../config/regions";
import { MOTION_EASE } from "../../config/motion";
import {
  formatCount,
  formatDecimal,
  formatPercent,
  formatRegionName,
} from "../../services/dashboardApi";

interface ContextualInspectorProps {
  target: InspectorTarget | null;
  onClose: () => void;
}

export function ContextualInspector({
  target,
  onClose,
}: ContextualInspectorProps) {
  const shouldReduceMotion = useReducedMotion();
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (target) {
      closeButtonRef.current?.focus();
    }
  }, [target]);

  return (
    <AnimatePresence>
      {target && (
        <motion.aside
          className="contextual-inspector"
          role="dialog"
          aria-modal="false"
          aria-label="Contextual scientific inspector"
          initial={shouldReduceMotion ? false : { opacity: 0, x: 26 }}
          animate={{ opacity: 1, x: 0 }}
          exit={shouldReduceMotion ? undefined : { opacity: 0, x: 24 }}
          transition={{ duration: 0.26, ease: MOTION_EASE }}
        >
          <header className="inspector-header">
            <div className="inspector-heading">
              <span className="inspector-kicker">CONTEXTUAL INSPECTOR</span>
              <h3>
                {target.kind === "region" &&
                  `${formatRegionName(target.regionName)} Region`}
                {target.kind === "model-evidence" &&
                  "MLP vs. GCN Validation Dossier"}
                {target.kind === "qualification" &&
                  "Uncertainty & Provenance Dossier"}
              </h3>
            </div>
            <button
              ref={closeButtonRef}
              type="button"
              className="inspector-close-btn"
              onClick={onClose}
              aria-label="Close inspector"
              title="Close inspector (Esc)"
            >
              <X size={16} />
            </button>
          </header>

          <div className="inspector-body">
            {target.kind === "region" && (() => {
              const meta =
                VERIFIED_REGIONS[target.regionName.toLowerCase()] ?? null;
              const summary = target.regionSummary;
              const total = target.totalBuildings;
              const regionCount = summary?.building_count ?? null;
              const share =
                regionCount !== null && total && total > 0
                  ? (regionCount / total) * 100
                  : null;
              const distEntries = summary
                ? Object.entries(summary.damage_distribution).sort(
                    (a, b) => Number(a[0]) - Number(b[0]),
                  )
                : [];

              return (
                <div className="inspector-section-stack">
                  <div className="inspector-meta-grid">
                    <div className="inspector-stat-box">
                      <span>BUILDINGS</span>
                      <strong>{formatCount(regionCount)}</strong>
                      {share !== null && <small>{share.toFixed(1)}% of total</small>}
                    </div>
                    <div className="inspector-stat-box">
                      <span>CENTROID (EPSG:4326)</span>
                      <strong>
                        {meta
                          ? `${meta.centroidLat.toFixed(4)}°N, ${meta.centroidLon.toFixed(4)}°E`
                          : "—"}
                      </strong>
                      <small>Configured region reference</small>
                    </div>
                  </div>

                  <div className="inspector-card">
                    <div className="inspector-card-title">
                      <Layers3 size={14} aria-hidden="true" />
                      <span>Recorded damage_lev Breakdown</span>
                    </div>
                    {distEntries.length === 0 ? (
                      <p className="inspector-muted">
                        Regional damage distribution is not loaded yet.
                      </p>
                    ) : (
                      <div className="inspector-bars">
                        {distEntries.map(([cls, count]) => {
                          const pct =
                            regionCount && regionCount > 0
                              ? (count / regionCount) * 100
                              : 0;
                          return (
                            <div className="inspector-bar-row" key={cls}>
                              <div className="inspector-bar-labels">
                                <span>Class {cls}</span>
                                <strong>
                                  {formatCount(count)} ({pct.toFixed(1)}%)
                                </strong>
                              </div>
                              <div className="inspector-bar-track">
                                <div
                                  className={`inspector-bar-fill class-${cls}`}
                                  style={{ width: `${Math.max(pct, 1.5)}%` }}
                                />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>
              );
            })()}

            {target.kind === "model-evidence" && (
              <div className="inspector-section-stack">
                <div className="inspector-meta-grid">
                  <div className="inspector-stat-box">
                    <span>MLP MACRO-F1</span>
                    <strong>{formatPercent(target.mlp.macro_f1)}</strong>
                    <small>
                      Acc {formatPercent(target.mlp.accuracy)} · Bal.{" "}
                      {formatPercent(target.mlp.balanced_accuracy)}
                    </small>
                  </div>
                  <div className="inspector-stat-box">
                    <span>GCN MACRO-F1</span>
                    <strong>{formatPercent(target.gcn.macro_f1)}</strong>
                    <small>
                      Acc {formatPercent(target.gcn.accuracy)} · Bal.{" "}
                      {formatPercent(target.gcn.balanced_accuracy)}
                    </small>
                  </div>
                </div>

                <div className="inspector-card">
                  <div className="inspector-card-title">
                    <span>Class-Wise Precision / Recall / F1</span>
                  </div>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th scope="col">Class</th>
                        <th scope="col">MLP Rec</th>
                        <th scope="col">GCN Rec</th>
                        <th scope="col">GCN Prec</th>
                      </tr>
                    </thead>
                    <tbody>
                      {target.gcn.class_metrics.map((gcnCls) => {
                        const mlpCls = target.mlp.class_metrics.find(
                          (m) => m.damage_class === gcnCls.damage_class,
                        );
                        const lowRecall =
                          gcnCls.recall < 0.2 ||
                          (mlpCls ? mlpCls.recall < 0.2 : false);
                        return (
                          <tr
                            key={gcnCls.damage_class}
                            className={lowRecall ? "row-alert" : undefined}
                          >
                            <td>Class {gcnCls.damage_class}</td>
                            <td className={mlpCls && mlpCls.recall < 0.2 ? "cell-warning" : undefined}>
                              {formatPercent(mlpCls?.recall)}
                            </td>
                            <td className={gcnCls.recall < 0.2 ? "cell-warning" : undefined}>
                              {formatPercent(gcnCls.recall)}
                            </td>
                            <td>{formatPercent(gcnCls.precision)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {target.kind === "qualification" && (
              <div className="inspector-section-stack">
                <div className="inspector-meta-grid">
                  <div className="inspector-stat-box">
                    <span>MEAN ENTROPY</span>
                    <strong>
                      {formatDecimal(
                        target.uncertainty?.mean_normalized_entropy,
                        3,
                      )}
                    </strong>
                    <small>Normalized [0, 1] scale</small>
                  </div>
                  <div className="inspector-stat-box">
                    <span>DISAGREEMENT</span>
                    <strong>
                      {formatCount(
                        target.uncertainty?.model_disagreement_count,
                      )}
                    </strong>
                    <small>
                      {target.buildingCount && target.uncertainty
                        ? `${formatPercent(
                            target.uncertainty.model_disagreement_count /
                              target.buildingCount,
                          )} of footprints`
                        : "MLP vs. GCN"}
                    </small>
                  </div>
                </div>

                <div className="qualification-callout" role="note">
                  <AlertTriangle size={16} aria-hidden="true" />
                  <div>
                    <strong>Backend Qualification Statement</strong>
                    <p>
                      {target.researchQualification ||
                        "No research qualification returned by API."}
                    </p>
                  </div>
                </div>

                <div className="inspector-card">
                  <div className="inspector-card-title">
                    <ShieldAlert size={14} aria-hidden="true" />
                    <span>Interpretation Boundaries</span>
                  </div>
                  <ul className="provenance-list">
                    <li>
                      Metrics come from out-of-fold spatial cross-validation.
                    </li>
                    <li>
                      Building labels lack independent field-audited ground-truth
                      provenance.
                    </li>
                    <li>
                      Proximity edges capture spatial distance, not verified
                      utility or transport infrastructure.
                    </li>
                  </ul>
                </div>

                {target.health && (
                  <div className="inspector-card">
                    <div className="inspector-card-title">
                      <Compass size={14} aria-hidden="true" />
                      <span>Registered Backend Datasets</span>
                    </div>
                    <div className="inspector-kv-list">
                      <div>
                        <span>Buildings</span>
                        <strong>{formatCount(target.health.building_count)}</strong>
                      </div>
                      <div>
                        <span>Simulation Tables</span>
                        <strong>
                          {Object.keys(target.health.simulation_datasets).length}
                        </strong>
                      </div>
                      <div>
                        <span>Statistical Comparisons</span>
                        <strong>
                          {formatCount(target.health.statistical_comparisons)}
                        </strong>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}
