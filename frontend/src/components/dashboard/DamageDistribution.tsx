import { useMemo } from "react";
import ReactECharts from "echarts-for-react";
import type { EChartsOption } from "echarts";
import { PieChart } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import type { ThemeMode } from "../../types/dashboard";
import { MOTION_EASE } from "../../config/motion";
import { formatCount } from "../../services/dashboardApi";
import { AnimatedNumber } from "../motion/AnimatedNumber";

type ReactEChartsInterop = typeof ReactECharts & {
  default?: typeof ReactECharts;
};
const EChartsReactComponent =
  (ReactECharts as ReactEChartsInterop).default ?? ReactECharts;

interface DamageDistributionProps {
  distribution: Record<string, number> | undefined;
  theme: ThemeMode;
  loading: boolean;
}

const SEVERITY_COLORS_DARK: Record<string, string> = {
  "1": "#22d3ee",
  "2": "#f59e0b",
  "3": "#fb923c",
  "4": "#f43f5e",
};

const SEVERITY_COLORS_LIGHT: Record<string, string> = {
  "1": "#0891b2",
  "2": "#d97706",
  "3": "#ea580c",
  "4": "#e11d48",
};

export function DamageDistribution({
  distribution,
  theme,
  loading,
}: DamageDistributionProps) {
  const shouldReduceMotion = useReducedMotion();
  const isDark = theme === "dark";
  const palette = isDark ? SEVERITY_COLORS_DARK : SEVERITY_COLORS_LIGHT;

  const items = useMemo(() => {
    if (!distribution) return [];
    return Object.entries(distribution)
      .map(([cls, count]) => ({ cls, count }))
      .filter((entry) => Number.isFinite(entry.count))
      .sort((a, b) => Number(a.cls) - Number(b.cls));
  }, [distribution]);

  const total = useMemo(
    () => items.reduce((sum, item) => sum + item.count, 0),
    [items],
  );

  const chartOption = useMemo<EChartsOption>(() => {
    const tooltipBg = isDark ? "#0a1526" : "#ffffff";
    const tooltipBorder = isDark ? "#23364f" : "#cbd5e1";
    const tooltipText = isDark ? "#edf3fa" : "#0f172a";
    const borderColor = isDark ? "#0c1729" : "#ffffff";

    return {
      animation: !shouldReduceMotion,
      animationDuration: shouldReduceMotion ? 0 : 620,
      animationEasing: "cubicOut",
      animationDurationUpdate: shouldReduceMotion ? 0 : 380,
      tooltip: {
        trigger: "item",
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tooltipText, fontSize: 12, fontFamily: "DM Sans" },
        formatter: "{b}: {c} ({d}%)",
      },
      series: [
        {
          name: "Damage Class",
          type: "pie",
          radius: ["54%", "80%"],
          center: ["50%", "50%"],
          avoidLabelOverlap: true,
          itemStyle: {
            borderRadius: 3,
            borderColor,
            borderWidth: 2,
          },
          label: { show: false },
          data: items.map((item) => ({
            name: `Class ${item.cls}`,
            value: item.count,
            itemStyle: { color: palette[item.cls] ?? "#64748b" },
          })),
        },
      ],
    };
  }, [items, isDark, palette, shouldReduceMotion]);

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <div className="panel-kicker">
            CLASS IMBALANCE · DAMAGE_CLASS_DISTRIBUTION
          </div>
          <h2>Damage Label Distribution</h2>
          <p>
            Observed counts across numeric <code>damage_lev</code> categories
            (1–4)
          </p>
        </div>
        <span className="panel-icon" aria-hidden="true">
          <PieChart size={16} />
        </span>
      </div>

      {loading && items.length === 0 ? (
        <div className="panel-state">Loading damage distribution…</div>
      ) : items.length === 0 ? (
        <div className="panel-state">
          <code>damage_class_distribution</code> is unavailable in the API
          response.
        </div>
      ) : (
        <div className="damage-layout">
          <div className="damage-donut-box">
            <EChartsReactComponent
              option={chartOption}
              notMerge
              lazyUpdate
              style={{ height: 196, width: "100%" }}
            />
            <div className="donut-center" aria-hidden="true">
              <span>TOTAL</span>
              <strong>
                <AnimatedNumber value={total} format="integer" />
              </strong>
            </div>
          </div>

          <div className="damage-breakdown" role="list">
            {items.map((item) => {
              const share = total > 0 ? (item.count / total) * 100 : 0;
              const color = palette[item.cls] ?? "#64748b";
              return (
                <div className="damage-row" key={item.cls} role="listitem">
                  <div className="damage-row-top">
                    <span className="damage-label">
                      <span
                        className="damage-swatch"
                        style={{ backgroundColor: color }}
                        aria-hidden="true"
                      />
                      <span>damage_lev {item.cls}</span>
                    </span>
                    <span className="damage-values">
                      <strong>{formatCount(item.count)}</strong>
                      <span>{share.toFixed(1)}%</span>
                    </span>
                  </div>
                  <div className="damage-bar-track" aria-hidden="true">
                    <motion.div
                      className="damage-bar-fill"
                      initial={shouldReduceMotion ? false : { scaleX: 0 }}
                      animate={{ scaleX: 1 }}
                      transition={{ duration: 0.55, ease: MOTION_EASE }}
                      style={{
                        width: `${Math.max(share, 1.5)}%`,
                        backgroundColor: color,
                        transformOrigin: "left center",
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
