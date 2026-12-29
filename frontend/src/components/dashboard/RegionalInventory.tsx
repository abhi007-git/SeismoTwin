import { useMemo } from "react";
import ReactECharts from "echarts-for-react";
import type { EChartsOption } from "echarts";
import { Layers3 } from "lucide-react";
import { useReducedMotion } from "motion/react";
import type { RegionSummary, ThemeMode } from "../../types/dashboard";
import { formatCount, formatRegionName } from "../../services/dashboardApi";

type ReactEChartsInterop = typeof ReactECharts & {
  default?: typeof ReactECharts;
};
const EChartsReactComponent =
  (ReactECharts as ReactEChartsInterop).default ?? ReactECharts;

interface RegionalInventoryProps {
  regions: RegionSummary[];
  totalBuildings: number | null;
  theme: ThemeMode;
  loading: boolean;
}

const CLASS_KEYS = ["1", "2", "3", "4"] as const;

const CLASS_COLORS_DARK: Record<string, string> = {
  "1": "#22d3ee",
  "2": "#f59e0b",
  "3": "#fb923c",
  "4": "#f43f5e",
};

const CLASS_COLORS_LIGHT: Record<string, string> = {
  "1": "#0891b2",
  "2": "#d97706",
  "3": "#ea580c",
  "4": "#e11d48",
};

export function RegionalInventory({
  regions,
  totalBuildings,
  theme,
  loading,
}: RegionalInventoryProps) {
  const shouldReduceMotion = useReducedMotion();
  const isDark = theme === "dark";
  const palette = isDark ? CLASS_COLORS_DARK : CLASS_COLORS_LIGHT;

  const hasDamageBreakdown = useMemo(
    () =>
      regions.some(
        (region) =>
          region.damage_distribution &&
          Object.keys(region.damage_distribution).length > 0,
      ),
    [regions],
  );

  const chartOption = useMemo<EChartsOption>(() => {
    const axisLabelColor = isDark ? "#8ea3be" : "#475569";
    const splitLineColor = isDark ? "rgba(148, 163, 184, 0.1)" : "#e2e8f0";
    const tooltipBg = isDark ? "#0a1526" : "#ffffff";
    const tooltipBorder = isDark ? "#23364f" : "#cbd5e1";
    const tooltipText = isDark ? "#edf3fa" : "#0f172a";

    const categories = regions.map((item) => formatRegionName(item.region));

    const series = hasDamageBreakdown
      ? CLASS_KEYS.map((cls) => ({
          name: `Class ${cls}`,
          type: "bar" as const,
          stack: "buildings",
          barMaxWidth: 44,
          emphasis: { focus: "series" as const },
          itemStyle: {
            color: palette[cls],
            borderRadius: cls === "4" ? [4, 4, 0, 0] : [0, 0, 0, 0],
          },
          data: regions.map((item) => item.damage_distribution?.[cls] ?? 0),
        }))
      : [
          {
            name: "Buildings",
            type: "bar" as const,
            barMaxWidth: 44,
            itemStyle: {
              color: palette["1"],
              borderRadius: [4, 4, 0, 0],
            },
            data: regions.map((item) => item.building_count),
          },
        ];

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
      },
      legend: hasDamageBreakdown
        ? {
            top: 0,
            right: 0,
            itemWidth: 10,
            itemHeight: 10,
            textStyle: {
              color: axisLabelColor,
              fontSize: 11,
              fontFamily: "DM Mono",
            },
          }
        : undefined,
      grid: {
        left: 52,
        right: 16,
        top: hasDamageBreakdown ? 34 : 18,
        bottom: 28,
      },
      xAxis: {
        type: "category",
        data: categories,
        axisLabel: {
          color: axisLabelColor,
          fontSize: 11,
          fontFamily: "DM Sans",
          fontWeight: 600,
        },
        axisLine: { lineStyle: { color: splitLineColor } },
        axisTick: { show: false },
      },
      yAxis: {
        type: "value",
        axisLabel: {
          color: axisLabelColor,
          fontSize: 10,
          fontFamily: "DM Mono",
          formatter: (val: number) =>
            val >= 1000 ? `${(val / 1000).toFixed(0)}k` : String(val),
        },
        splitLine: { lineStyle: { color: splitLineColor, type: "dashed" } },
      },
      series,
    };
  }, [regions, hasDamageBreakdown, isDark, palette, shouldReduceMotion]);

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <div className="panel-kicker">SPATIAL COVERAGE · /API/V1/REGIONS</div>
          <h2>Regional Building Inventory</h2>
          <p>
            Footprints per study region segmented by recorded numeric{" "}
            <code>damage_lev</code>
          </p>
        </div>
        <span className="panel-icon" aria-hidden="true">
          <Layers3 size={16} />
        </span>
      </div>

      {loading && regions.length === 0 ? (
        <div className="panel-state">Loading regional inventory…</div>
      ) : regions.length === 0 ? (
        <div className="panel-state">
          Regional inventory data is unavailable from the API.
        </div>
      ) : (
        <>
          <div className="chart-wrap">
            <EChartsReactComponent
              option={chartOption}
              notMerge
              lazyUpdate
              style={{ height: 245, width: "100%" }}
            />
          </div>

          <div className="region-strip" aria-label="Regional building counts">
            {regions.map((item) => {
              const share =
                totalBuildings && totalBuildings > 0
                  ? ((item.building_count / totalBuildings) * 100).toFixed(1)
                  : null;
              return (
                <div className="region-chip" key={item.region}>
                  <span className="region-chip-name">
                    {formatRegionName(item.region)}
                  </span>
                  <strong className="region-chip-count">
                    {formatCount(item.building_count)}
                  </strong>
                  {share && <span className="region-chip-share">{share}%</span>}
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
