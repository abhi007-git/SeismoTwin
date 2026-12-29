import { useMemo } from "react";
import ReactECharts from "echarts-for-react";
import type { EChartsOption } from "echarts";
import { AlertCircle, BarChart3, GitCompareArrows } from "lucide-react";
import { useReducedMotion } from "motion/react";
import type { ClassMetric, ModelMetrics, ThemeMode } from "../../types/dashboard";
import { formatCount, formatPercent } from "../../services/dashboardApi";

type ReactEChartsInterop = typeof ReactECharts & {
  default?: typeof ReactECharts;
};
const EChartsReactComponent =
  (ReactECharts as ReactEChartsInterop).default ?? ReactECharts;

interface ModelPerformanceProps {
  mlp: ModelMetrics | undefined;
  gcn: ModelMetrics | undefined;
  theme: ThemeMode;
  loading: boolean;
}

const LOW_RECALL_THRESHOLD = 0.2;

export function ModelPerformance({
  mlp,
  gcn,
  theme,
  loading,
}: ModelPerformanceProps) {
  const shouldReduceMotion = useReducedMotion();
  const isDark = theme === "dark";

  const comparisonOption = useMemo<EChartsOption>(() => {
    const axisColor = isDark ? "#8ea3be" : "#475569";
    const splitColor = isDark ? "rgba(148, 163, 184, 0.1)" : "#e2e8f0";
    const tooltipBg = isDark ? "#0a1526" : "#ffffff";
    const tooltipBorder = isDark ? "#23364f" : "#cbd5e1";
    const tooltipText = isDark ? "#edf3fa" : "#0f172a";

    const mlpColor = isDark ? "#818cf8" : "#4f46e5";
    const gcnColor = isDark ? "#22d3ee" : "#0891b2";

    const toPct = (v: number | undefined) =>
      typeof v === "number" ? Number((v * 100).toFixed(2)) : 0;

    return {
      animation: !shouldReduceMotion,
      animationDuration: shouldReduceMotion ? 0 : 620,
      animationEasing: "cubicOut",
      animationDurationUpdate: shouldReduceMotion ? 0 : 380,
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tooltipText, fontSize: 12, fontFamily: "DM Sans" },
        valueFormatter: (val) => `${val}%`,
      },
      legend: {
        top: 0,
        right: 0,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: axisColor, fontSize: 11, fontFamily: "DM Mono" },
      },
      grid: { left: 46, right: 14, top: 34, bottom: 26 },
      xAxis: {
        type: "category",
        data: ["Accuracy", "Balanced Acc.", "Macro-F1"],
        axisLabel: { color: axisColor, fontSize: 11, fontWeight: 600 },
        axisLine: { lineStyle: { color: splitColor } },
        axisTick: { show: false },
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 100,
        axisLabel: {
          color: axisColor,
          fontSize: 10,
          fontFamily: "DM Mono",
          formatter: "{value}%",
        },
        splitLine: { lineStyle: { color: splitColor, type: "dashed" } },
      },
      series: [
        {
          name: "MLP",
          type: "bar",
          barMaxWidth: 28,
          itemStyle: { color: mlpColor, borderRadius: [4, 4, 0, 0] },
          data: [
            toPct(mlp?.accuracy),
            toPct(mlp?.balanced_accuracy),
            toPct(mlp?.macro_f1),
          ],
        },
        {
          name: "GCN",
          type: "bar",
          barMaxWidth: 28,
          itemStyle: { color: gcnColor, borderRadius: [4, 4, 0, 0] },
          data: [
            toPct(gcn?.accuracy),
            toPct(gcn?.balanced_accuracy),
            toPct(gcn?.macro_f1),
          ],
        },
      ],
    };
  }, [mlp, gcn, isDark, shouldReduceMotion]);

  const classRows = useMemo(() => {
    const mlpMap = new Map<number, ClassMetric>();
    const gcnMap = new Map<number, ClassMetric>();

    mlp?.class_metrics?.forEach((m) => mlpMap.set(m.damage_class, m));
    gcn?.class_metrics?.forEach((m) => gcnMap.set(m.damage_class, m));

    const classes = Array.from(
      new Set([...mlpMap.keys(), ...gcnMap.keys()]),
    ).sort((a, b) => a - b);

    return classes.map((cls) => ({
      damageClass: cls,
      mlp: mlpMap.get(cls),
      gcn: gcnMap.get(cls),
      support: gcnMap.get(cls)?.support ?? mlpMap.get(cls)?.support ?? 0,
    }));
  }, [mlp, gcn]);

  const classRecallOption = useMemo<EChartsOption>(() => {
    const axisColor = isDark ? "#8ea3be" : "#475569";
    const splitColor = isDark ? "rgba(148, 163, 184, 0.1)" : "#e2e8f0";
    const tooltipBg = isDark ? "#0a1526" : "#ffffff";
    const tooltipBorder = isDark ? "#23364f" : "#cbd5e1";
    const tooltipText = isDark ? "#edf3fa" : "#0f172a";

    const mlpColor = isDark ? "#818cf8" : "#4f46e5";
    const gcnColor = isDark ? "#22d3ee" : "#0891b2";

    const toPct = (v: number | undefined) =>
      typeof v === "number" ? Number((v * 100).toFixed(2)) : 0;

    return {
      animation: !shouldReduceMotion,
      animationDuration: shouldReduceMotion ? 0 : 620,
      animationEasing: "cubicOut",
      animationDurationUpdate: shouldReduceMotion ? 0 : 380,
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tooltipText, fontSize: 12, fontFamily: "DM Sans" },
        valueFormatter: (val) => `${val}%`,
      },
      legend: {
        top: 0,
        right: 0,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: axisColor, fontSize: 11, fontFamily: "DM Mono" },
      },
      grid: { left: 46, right: 14, top: 34, bottom: 26 },
      xAxis: {
        type: "category",
        data: classRows.map((row) => `Class ${row.damageClass}`),
        axisLabel: { color: axisColor, fontSize: 11, fontWeight: 600 },
        axisLine: { lineStyle: { color: splitColor } },
        axisTick: { show: false },
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 100,
        axisLabel: {
          color: axisColor,
          fontSize: 10,
          fontFamily: "DM Mono",
          formatter: "{value}%",
        },
        splitLine: { lineStyle: { color: splitColor, type: "dashed" } },
      },
      series: [
        {
          name: "MLP Recall",
          type: "bar",
          barMaxWidth: 24,
          itemStyle: { color: mlpColor, borderRadius: [4, 4, 0, 0] },
          data: classRows.map((row) => toPct(row.mlp?.recall)),
        },
        {
          name: "GCN Recall",
          type: "bar",
          barMaxWidth: 24,
          itemStyle: { color: gcnColor, borderRadius: [4, 4, 0, 0] },
          data: classRows.map((row) => toPct(row.gcn?.recall)),
        },
      ],
    };
  }, [classRows, isDark, shouldReduceMotion]);

  const lowRecallClasses = useMemo(
    () =>
      classRows
        .filter((row) => {
          const mlpLow =
            typeof row.mlp?.recall === "number" &&
            row.mlp.recall < LOW_RECALL_THRESHOLD;
          const gcnLow =
            typeof row.gcn?.recall === "number" &&
            row.gcn.recall < LOW_RECALL_THRESHOLD;
          return mlpLow || gcnLow;
        })
        .map((row) => `Class ${row.damageClass}`),
    [classRows],
  );

  const hasModels = Boolean(mlp && gcn);

  const macroDelta =
    mlp && gcn ? (gcn.macro_f1 - mlp.macro_f1) * 100 : null;
  const balDelta =
    mlp && gcn ? (gcn.balanced_accuracy - mlp.balanced_accuracy) * 100 : null;

  return (
    <div className="model-grid">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <div className="panel-kicker">
              MODEL BENCHMARK · SPATIAL VALIDATION
            </div>
            <h2>MLP vs. GCN Performance Comparison</h2>
            <p>
              Aggregate accuracy compared against class-balanced metrics across{" "}
              {mlp ? formatCount(mlp.sample_count) : "—"} out-of-fold records
            </p>
          </div>
          <span className="panel-icon" aria-hidden="true">
            <GitCompareArrows size={16} />
          </span>
        </div>

        {loading && !hasModels ? (
          <div className="panel-state">Loading model validation metrics…</div>
        ) : !hasModels || !mlp || !gcn ? (
          <div className="panel-state">
            Model validation metrics are unavailable from the API.
          </div>
        ) : (
          <>
            <div className="chart-wrap">
              <EChartsReactComponent
                option={comparisonOption}
                notMerge
                lazyUpdate
                style={{ height: 210, width: "100%" }}
              />
            </div>

            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Metric</th>
                    <th scope="col">MLP</th>
                    <th scope="col">GCN</th>
                    <th scope="col">GCN − MLP</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Accuracy</td>
                    <td>{formatPercent(mlp.accuracy)}</td>
                    <td>{formatPercent(gcn.accuracy)}</td>
                    <td>
                      {`${(gcn.accuracy - mlp.accuracy) * 100 >= 0 ? "+" : ""}${(
                        (gcn.accuracy - mlp.accuracy) *
                        100
                      ).toFixed(1)} pp`}
                    </td>
                  </tr>
                  <tr>
                    <td>Balanced Accuracy</td>
                    <td>{formatPercent(mlp.balanced_accuracy)}</td>
                    <td>{formatPercent(gcn.balanced_accuracy)}</td>
                    <td>
                      {balDelta !== null
                        ? `${balDelta >= 0 ? "+" : ""}${balDelta.toFixed(1)} pp`
                        : "—"}
                    </td>
                  </tr>
                  <tr>
                    <td>Macro-F1</td>
                    <td>{formatPercent(mlp.macro_f1)}</td>
                    <td>{formatPercent(gcn.macro_f1)}</td>
                    <td>
                      {macroDelta !== null
                        ? `${macroDelta >= 0 ? "+" : ""}${macroDelta.toFixed(1)} pp`
                        : "—"}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <div className="panel-kicker">
              PER-CLASS EVIDENCE · RECALL & F1 DEFICITS
            </div>
            <h2>Class-Wise Performance Evidence</h2>
            <p>
              Recall and F1 per <code>damage_lev</code> category exposing
              minority-class sensitivity
            </p>
          </div>
          <span className="panel-icon" aria-hidden="true">
            <BarChart3 size={16} />
          </span>
        </div>

        {loading && classRows.length === 0 ? (
          <div className="panel-state">Loading class-wise metrics…</div>
        ) : classRows.length === 0 ? (
          <div className="panel-state">
            Class-level metrics are unavailable in the API response.
          </div>
        ) : (
          <>
            <div className="chart-wrap">
              <EChartsReactComponent
                option={classRecallOption}
                notMerge
                lazyUpdate
                style={{ height: 210, width: "100%" }}
              />
            </div>

            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Class</th>
                    <th scope="col">Support</th>
                    <th scope="col">MLP Recall</th>
                    <th scope="col">GCN Recall</th>
                    <th scope="col">MLP F1</th>
                    <th scope="col">GCN F1</th>
                  </tr>
                </thead>
                <tbody>
                  {classRows.map((row) => {
                    const gcnRecall = row.gcn?.recall;
                    const mlpRecall = row.mlp?.recall;
                    const isDeficit =
                      (typeof gcnRecall === "number" &&
                        gcnRecall < LOW_RECALL_THRESHOLD) ||
                      (typeof mlpRecall === "number" &&
                        mlpRecall < LOW_RECALL_THRESHOLD);

                    return (
                      <tr
                        key={row.damageClass}
                        className={isDeficit ? "row-alert" : undefined}
                      >
                        <td>
                          <span className="class-cell">
                            <span>Class {row.damageClass}</span>
                            {isDeficit && (
                              <span className="deficit-tag">LOW RECALL</span>
                            )}
                          </span>
                        </td>
                        <td>{formatCount(row.support)}</td>
                        <td
                          className={
                            typeof mlpRecall === "number" &&
                            mlpRecall < LOW_RECALL_THRESHOLD
                              ? "cell-warning"
                              : undefined
                          }
                        >
                          {formatPercent(mlpRecall)}
                        </td>
                        <td
                          className={
                            typeof gcnRecall === "number" &&
                            gcnRecall < LOW_RECALL_THRESHOLD
                              ? "cell-warning"
                              : undefined
                          }
                        >
                          {formatPercent(gcnRecall)}
                        </td>
                        <td>{formatPercent(row.mlp?.f1)}</td>
                        <td>{formatPercent(row.gcn?.f1)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {lowRecallClasses.length > 0 && (
              <div className="evidence-callout" role="note">
                <AlertCircle size={15} aria-hidden="true" />
                <span>
                  Severe recall collapse observed on{" "}
                  <strong>{lowRecallClasses.join(" & ")}</strong> (&lt; 20%
                  recall). Aggregate accuracy overstates minority-class
                  detection reliability.
                </span>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
