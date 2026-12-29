import { useId, useMemo } from "react";
import type { ReactNode } from "react";
import ReactECharts from "echarts-for-react";
import type { EChartsOption } from "echarts";
import { useReducedMotion } from "motion/react";
import type { ThemeMode } from "../../types/dashboard";
import {
  getChartThemeTokens,
  type ChartThemeTokens,
} from "../../config/themeTokens";
import { EmptyState } from "./EmptyState";
import { LoadingState } from "./LoadingState";

type ReactEChartsInterop = typeof ReactECharts & {
  default?: typeof ReactECharts;
};

const EChartsReactComponent =
  (ReactECharts as ReactEChartsInterop).default ?? ReactECharts;

export type EChartOptionResolver =
  | EChartsOption
  | ((tokens: ChartThemeTokens) => EChartsOption);

export interface EChartSurfaceProps {
  option?: EChartOptionResolver | null;
  theme: ThemeMode;
  height?: number | string;
  loading?: boolean;
  loadingMessage?: string;
  loadingLines?: number;
  empty?: boolean;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyFieldName?: string;
  emptyAction?: ReactNode;
  ariaLabel: string;
  description?: string;
  className?: string;
  notMerge?: boolean;
  lazyUpdate?: boolean;
}

export function EChartSurface({
  option,
  theme,
  height = 220,
  loading = false,
  loadingMessage = "Loading chart telemetry…",
  loadingLines = 2,
  empty = false,
  emptyTitle,
  emptyDescription = "Visualization data is unavailable from the API.",
  emptyFieldName,
  emptyAction,
  ariaLabel,
  description,
  className = "",
  notMerge = true,
  lazyUpdate = true,
}: EChartSurfaceProps) {
  const shouldReduceMotion = useReducedMotion();
  const captionId = useId();

  const chartTokens = useMemo(() => getChartThemeTokens(theme), [theme]);

  const resolvedOption = useMemo<EChartsOption | null>(() => {
    if (empty || !option) {
      return null;
    }

    const baseOption = typeof option === "function" ? option(chartTokens) : option;

    const mergedTextStyle = {
      color: chartTokens.axisText,
      fontFamily: chartTokens.fontBody,
      ...baseOption.textStyle,
    };

    const mergedTooltip =
      baseOption.tooltip &&
      !Array.isArray(baseOption.tooltip) &&
      typeof baseOption.tooltip === "object"
        ? {
            backgroundColor: chartTokens.tooltipBg,
            borderColor: chartTokens.tooltipBorder,
            borderWidth: 1,
            ...baseOption.tooltip,
            textStyle: {
              color: chartTokens.tooltipText,
              fontFamily: chartTokens.fontBody,
              fontSize: 12,
              ...baseOption.tooltip.textStyle,
            },
          }
        : baseOption.tooltip;

    if (shouldReduceMotion) {
      return {
        ...baseOption,
        textStyle: mergedTextStyle,
        ...(mergedTooltip !== undefined ? { tooltip: mergedTooltip } : {}),
        animation: false,
        animationDuration: 0,
        animationDurationUpdate: 0,
      };
    }

    return {
      ...baseOption,
      textStyle: mergedTextStyle,
      ...(mergedTooltip !== undefined ? { tooltip: mergedTooltip } : {}),
      animation: baseOption.animation ?? true,
    };
  }, [option, empty, chartTokens, shouldReduceMotion]);

  return (
    <figure
      className={`st-chart-figure ${className}`.trim()}
      aria-label={ariaLabel}
      aria-describedby={captionId}
    >
      <figcaption id={captionId} className="sr-only">
        {description ?? ariaLabel}
      </figcaption>

      {loading ? (
        <LoadingState message={loadingMessage} lines={loadingLines} />
      ) : resolvedOption === null ? (
        <EmptyState
          title={emptyTitle}
          description={emptyDescription}
          fieldName={emptyFieldName}
          action={emptyAction}
        />
      ) : (
        <div
          className="chart-wrap st-chart-surface"
          data-chart-theme={chartTokens.mode}
        >
          <EChartsReactComponent
            option={resolvedOption}
            notMerge={notMerge}
            lazyUpdate={lazyUpdate}
            style={{ height, width: "100%" }}
          />
        </div>
      )}
    </figure>
  );
}
